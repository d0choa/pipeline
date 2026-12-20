import itertools
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import polars as pl
import pytest
from otter.config.model import Config

from pts.transformers.clinical_mira.record_store import ComputeAborted, read_records
from pts.transformers.clinical_mira.side_effects import extract
from pts.transformers.clinical_mira.side_effects.extract import (
    EXTRACT_EFFORT,
    EXTRACT_MAX_TOKENS,
    extract_units,
    merge_parts,
    needs_retry,
    record_text,
    side_effects_revision,
)
from pts.transformers.clinical_mira.side_effects.schemas import (
    SideEffectExtraction,
    SideEffectExtractionV8,
    load_prompt,
)
from pts.transformers.clinical_mira.side_effects.units import UNIT_RENDER_VERSION, Unit
from pts.transformers.clinical_mira.staged_outputs import SIDE_EFFECTS_EMA


class FakeBatches:
    """Message Batches stand-in answering every request with no adverse events, except the first batch's ``expire``."""

    def __init__(self, expire_batches: int = 0) -> None:
        self.expire_batches = expire_batches
        self.created: list[list[dict]] = []

    def create(self, *, requests: list[dict]) -> SimpleNamespace:
        self.created.append(requests)
        return SimpleNamespace(id=f'batch_{len(self.created)}', processing_status='ended')

    def retrieve(self, batch_id: str) -> SimpleNamespace:
        return SimpleNamespace(id=batch_id, processing_status='ended', request_counts=SimpleNamespace(processing=0))

    def results(self, batch_id: str):
        requests = self.created[int(batch_id.split('_')[1]) - 1]
        for request in requests:
            if int(batch_id.split('_')[1]) <= self.expire_batches:
                yield SimpleNamespace(custom_id=request['custom_id'], result=SimpleNamespace(type='expired'))
                continue
            message = SimpleNamespace(
                stop_reason='end_turn',
                content=[SimpleNamespace(type='text', text=json.dumps({'adverse_events': []}))],
                usage=SimpleNamespace(
                    input_tokens=10, output_tokens=5, cache_read_input_tokens=0, cache_creation_input_tokens=0
                ),
            )
            yield SimpleNamespace(
                custom_id=request['custom_id'], result=SimpleNamespace(type='succeeded', message=message)
            )


def _client(batches: FakeBatches) -> Any:
    return SimpleNamespace(messages=SimpleNamespace(batches=batches))


def _config(tmp_path: Path) -> Config:
    return Config(step='test', steps=['test'], work_path=tmp_path / 'work')


def _unit(key: str) -> Unit:
    return Unit(
        unit_key=key,
        ema_product_number='EMEA/H/C/000001',
        smpc_id='smpc-1',
        page=4,
        pdf=b'%PDF-1.7 fake',
        page_text='rash',
        has_context=False,
    )


UNITS = [_unit('u1'), _unit('u2')]


@pytest.fixture(autouse=True)
def _distinct_run_ids(monkeypatch: pytest.MonkeyPatch) -> None:
    """Give each run a distinct id, as the second-resolution clock does between real runs."""
    counter = itertools.count()
    monkeypatch.setattr(extract, 'new_run_id', lambda snapshot: f'{snapshot}-{next(counter)}')


def _extract(tmp_path: Path, batches: FakeBatches, run: int) -> pl.DataFrame:
    return extract_units(
        UNITS,
        run=run,
        store_uri=str(tmp_path / 'store'),
        snapshot='v1',
        config=_config(tmp_path),
        client=_client(batches),
    )


def test_extract_three_runs_are_separate_records(tmp_path: Path) -> None:
    batches = FakeBatches()

    frames = [_extract(tmp_path, batches, run) for run in range(3)]

    assert len(batches.created) == 3
    for run, frame in enumerate(frames):
        assert frame['unit_key'].to_list() == ['u1', 'u2']
        assert frame['run'].to_list() == [run, run]
        assert frame['output'].null_count() == 0
        assert frame['error'].null_count() == 2

    again = _extract(tmp_path, batches, 0)

    assert len(batches.created) == 3
    assert again['output'].null_count() == 0


def test_effort_changes_revision(tmp_path: Path) -> None:
    store = str(tmp_path / 'store')
    for effort in ('low', 'medium'):
        extract_units(
            UNITS, run=0, store_uri=store, snapshot='v1', config=_config(tmp_path), client=_client(FakeBatches()),
            effort=effort,
        )  # fmt: skip

    records = read_records(str(tmp_path / 'store' / 'side_effects_extract'), _config(tmp_path), pl.String())
    low, medium = (
        side_effects_revision(
            'claude-haiku-5-5',
            load_prompt('extract_v8'),
            UNIT_RENDER_VERSION,
            e,
            EXTRACT_MAX_TOKENS,
            schema=SideEffectExtractionV8,
        )
        for e in ('low', 'medium')
    )
    assert low != medium
    assert set(records['model_revision'].unique().to_list()) == {low, medium}
    assert records.height == 2 * len(UNITS)


def test_prompt_changes_revision(tmp_path: Path) -> None:
    store = str(tmp_path / 'store')
    for prompt in ('extract_v3', 'extract_v4', 'extract_v5', 'extract_v6', 'extract_v7'):
        extract_units(
            UNITS, run=0, store_uri=store, snapshot='v1', config=_config(tmp_path), client=_client(FakeBatches()),
            prompt=prompt,
        )  # fmt: skip

    records = read_records(str(tmp_path / 'store' / 'side_effects_extract'), _config(tmp_path), pl.String())
    v2, v3, v4, v5, v6, v7 = (
        side_effects_revision(
            'claude-haiku-5-5', load_prompt(p), UNIT_RENDER_VERSION, EXTRACT_EFFORT, EXTRACT_MAX_TOKENS
        )
        for p in ('extract_v2', 'extract_v3', 'extract_v4', 'extract_v5', 'extract_v6', 'extract_v7')
    )
    assert len({v2, v3, v4, v5, v6, v7}) == 6
    assert set(records['model_revision'].unique().to_list()) == {v3, v4, v5, v6, v7}


def test_extract_units_uses_v8_by_default(tmp_path: Path) -> None:
    _extract(tmp_path, FakeBatches(), 0)

    expected = side_effects_revision(
        'claude-haiku-5-5',
        load_prompt('extract_v8'),
        UNIT_RENDER_VERSION,
        EXTRACT_EFFORT,
        EXTRACT_MAX_TOKENS,
        schema=SideEffectExtractionV8,
    )
    records = read_records(str(tmp_path / 'store' / 'side_effects_extract'), _config(tmp_path), pl.String())
    revisions = records['model_revision'].unique().to_list()
    assert revisions == [expected]


def test_extract_sends_the_pdf_as_a_document_block(tmp_path: Path) -> None:
    batches = FakeBatches()

    _extract(tmp_path, batches, 0)

    content = batches.created[0][0]['params']['messages'][0]['content']
    assert [block['type'] for block in content] == ['document', 'text']
    assert content[0]['source']['media_type'] == 'application/pdf'
    assert content[1]['text'] == extract.PDF_TASK


def test_extract_systemic_failure_retried(tmp_path: Path) -> None:
    batches = FakeBatches(expire_batches=1)

    frame = _extract(tmp_path, batches, 0)

    assert len(batches.created) == 2
    assert frame['output'].null_count() == 0
    assert frame['error'].null_count() == 2
    records = read_records(str(tmp_path / 'store' / 'side_effects_extract'), _config(tmp_path), pl.String())
    assert records['status'].to_list() == ['ok', 'ok']


def test_extract_unit_expiring_every_round_comes_back_with_the_error(tmp_path: Path) -> None:
    batches = FakeBatches(expire_batches=10)

    frame = _extract(tmp_path, batches, 0)

    assert len(batches.created) == 3
    assert frame['output'].null_count() == 2
    assert frame['error'].to_list() == ['expired', 'expired']
    records = read_records(str(tmp_path / 'store' / 'side_effects_extract'), _config(tmp_path), pl.String())
    assert records.is_empty()


def test_extract_without_client_or_workspace_aborts(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv(extract.WORKSPACE_ID_ENV, raising=False)

    with pytest.raises(ComputeAborted, match=extract.WORKSPACE_ID_ENV):
        extract_units(UNITS, run=0, store_uri=str(tmp_path / 'store'), snapshot='v1', config=_config(tmp_path))


def test_revision_follows_everything_that_shapes_an_answer() -> None:
    base = ('m', 'prompt', UNIT_RENDER_VERSION, 'medium', 32000)

    revisions = {
        side_effects_revision(*base),
        side_effects_revision('other', *base[1:]),
        side_effects_revision(base[0], 'other', *base[2:]),
        side_effects_revision(*base[:2], UNIT_RENDER_VERSION + 1, *base[3:]),
        side_effects_revision(*base[:3], 'high', base[4]),
        side_effects_revision(*base[:4], 1),
    }

    assert len(revisions) == 6


def _output(quotes: list[str | None]) -> str:
    contexts = [{'frequency_word': 'common', 'evidence_quote': q, 'source': 'clinical_trial'} for q in quotes]
    return json.dumps({'adverse_events': [{'adverse_event': 'x', 'assertion': 'observed', 'contexts': contexts}]})


def test_needs_retry() -> None:
    assert needs_retry(_output([None] * 6 + ['q'] * 4))
    assert needs_retry(_output([''] * 6 + ['q'] * 4))
    assert not needs_retry(_output([None] * 5 + ['q'] * 5))
    assert not needs_retry(_output([None] * 3))
    assert not needs_retry(None)


def test_record_text_attempt_one_unchanged() -> None:
    assert record_text(UNITS[0], 2) == 'u1|run=2'
    assert record_text(UNITS[0], 2, 1) == 'u1|run=2'
    assert record_text(UNITS[0], 2, 2) == 'u1|run=2|attempt=2'


def test_extract_v5_prompt_rules() -> None:
    prompt = load_prompt('extract_v5')
    for phrase in ('includes', 'footnote', 'other medicines of the class', '"<"'):
        assert phrase in prompt


def test_extract_v6_prompt_rules() -> None:
    prompt = load_prompt('extract_v6')
    phrases = ('includes', '"<"', 'names another medicine, product or the class', 'was not seen with this medicine')
    for phrase in phrases:
        assert phrase in prompt

    assert 'is not a frequency of any one event' not in prompt


def test_extract_v7_prompt_rules() -> None:
    prompt = load_prompt('extract_v7')
    phrases = ('never leave it empty', 'indented under another', 'reports of', 'is two events', '"comparator: "')
    for phrase in (*phrases, 'among patients with'):
        assert phrase in prompt

    assert 'when it is about the pharmacological class, "class_effect"' not in prompt


def _event_output(term: str) -> str:
    context = {'frequency_word': 'common', 'evidence_quote': term, 'source': 'clinical_trial'}
    event = {'adverse_event': term, 'term_canonical': None, 'assertion': 'observed', 'contexts': [context]}
    return json.dumps({'adverse_events': [event]})


def test_merge_parts_concatenates_events() -> None:
    merged = SideEffectExtraction.model_validate_json(
        merge_parts([_event_output('Contusion'), _event_output('Angioedema')], SideEffectExtraction)
    )

    assert [event.adverse_event for event in merged.adverse_events] == ['Contusion', 'Angioedema']


# Kalydeco (EMEA/H/C/002494) section 4.8, Table 4 and its footnotes
KALYDECO_DAGGER = (
    'Adverse reaction and frequency reported from clinical studies with ivacaftor in combination with '
    'ivacaftor/tezacaftor/elexacaftor.'
)
KALYDECO_STAR = (
    'Adverse reaction and frequency reported from clinical studies with ivacaftor in combination with '
    'tezacaftor/ivacaftor.'
)
KALYDECO_TABLE_4 = (
    'Table 4 reflects the adverse reactions observed with ivacaftor monotherapy in clinical trials (placebo-'
    'controlled and uncontrolled studies)'
)
KALYDECO_ADDITIONAL = (
    'Additional adverse reactions observed with ivacaftor in a combination regimen with tezacaftor/ivacaftor '
    'and/or in a combination regimen with ivacaftor/tezacaftor/elexacaftor are also provided in Table 4.'
)
KALYDECO_TRANSAMINASES = (
    'During the 48-week placebo-controlled studies 770-102 and 770-103 of ivacaftor as monotherapy in patients aged '
    '6 years and older'
)


def _v8_output(term: str, footnotes: list[tuple[str, str]], scopes: list[tuple[str, str, str | None]]) -> str:
    context = {
        'frequency_word': 'common',
        'evidence_quote': f'{term}† common',
        'source': 'clinical_trial',
        'table_number': 'Table 4',
        'table_caption': 'Table 4: Adverse reactions',
        'column_header': 'Frequency',
        'row_marks': ['†'],
    }
    event = {'adverse_event': term, 'assertion': 'observed', 'contexts': [context]}
    return json.dumps({
        'adverse_events': [event],
        'footnotes': [{'marker': m, 'text': t, 'table_number': 'Table 4'} for m, t in footnotes],
        'scope_statements': [
            {'text': t, 'treatment': treatment, 'source': 'clinical_trial', 'applies_to': a}
            for t, a, treatment in scopes
        ],
    })


def test_merge_parts_keeps_footnotes_once() -> None:
    first = _v8_output('Influenza', [('*', KALYDECO_STAR), ('†', KALYDECO_DAGGER)], [])
    second = _v8_output('Hypoglycaemia', [('†', KALYDECO_DAGGER)], [])

    merged = SideEffectExtractionV8.model_validate_json(merge_parts([first, second], SideEffectExtractionV8))

    assert [event.adverse_event for event in merged.adverse_events] == ['Influenza', 'Hypoglycaemia']
    assert [(f.marker, f.text) for f in merged.footnotes] == [('*', KALYDECO_STAR), ('†', KALYDECO_DAGGER)]
    assert merged.adverse_events[1].contexts[0].row_marks == ['†']


def test_merge_parts_keeps_a_footnote_of_another_table() -> None:
    first = _v8_output('Influenza', [('†', KALYDECO_DAGGER)], [])
    other = json.loads(_v8_output('Hypoglycaemia', [('†', KALYDECO_DAGGER)], []))
    other['footnotes'][0]['table_number'] = None

    merged = SideEffectExtractionV8.model_validate_json(merge_parts([first, json.dumps(other)], SideEffectExtractionV8))

    assert [f.table_number for f in merged.footnotes] == ['Table 4', None]


def test_merge_parts_keeps_scope_order() -> None:
    table = (KALYDECO_TABLE_4, 'Table 4', 'ivacaftor monotherapy')
    additional = (KALYDECO_ADDITIONAL, 'Table 4', 'ivacaftor in a combination regimen with tezacaftor/ivacaftor')
    following = (KALYDECO_TRANSAMINASES, 'following text', 'ivacaftor as monotherapy')
    first = _v8_output('Influenza', [], [table, additional])
    second = _v8_output('Hypoglycaemia', [], [additional, following])

    merged = SideEffectExtractionV8.model_validate_json(merge_parts([first, second], SideEffectExtractionV8))

    assert [(s.text, s.applies_to) for s in merged.scope_statements] == [
        (KALYDECO_TABLE_4, 'Table 4'),
        (KALYDECO_ADDITIONAL, 'Table 4'),
        (KALYDECO_TRANSAMINASES, 'following text'),
    ]


def test_v7_revision_unchanged() -> None:
    revision = side_effects_revision('claude-haiku-5-5', load_prompt('extract_v7'), 1, 'medium', 32000)

    assert revision == 'efc671f659fab89beef1c6b47bbdfc42a27d193a89f25ab298ad9dd2c02ea5dc'


def test_v8_revision_unchanged() -> None:
    # the sample's stored v8 records carry over to the full run only while this holds
    revision = SIDE_EFFECTS_EMA.revisions('claude-sonnet-5-5')['claude-haiku-5-5']

    assert revision == '3c6af1d4089cc07d786fdcf56147423aca87c0246e65dd928920795f2b7c8cd2'


def test_v8_revision_differs_and_uses_v8_schema(tmp_path: Path) -> None:
    batches = FakeBatches()
    extract_units(
        UNITS, run=0, store_uri=str(tmp_path / 'store'), snapshot='v1', config=_config(tmp_path),
        client=_client(batches), prompt='extract_v8',
    )  # fmt: skip

    v8 = load_prompt('extract_v8')
    expected = side_effects_revision(
        'claude-haiku-5-5', v8, UNIT_RENDER_VERSION, EXTRACT_EFFORT, EXTRACT_MAX_TOKENS, schema=SideEffectExtractionV8
    )
    v7_schema = side_effects_revision('claude-haiku-5-5', v8, UNIT_RENDER_VERSION, EXTRACT_EFFORT, EXTRACT_MAX_TOKENS)
    v7 = side_effects_revision(
        'claude-haiku-5-5', load_prompt('extract_v7'), UNIT_RENDER_VERSION, EXTRACT_EFFORT, EXTRACT_MAX_TOKENS
    )
    assert len({expected, v7_schema, v7}) == 3
    records = read_records(str(tmp_path / 'store' / 'side_effects_extract'), _config(tmp_path), pl.String())
    assert records['model_revision'].unique().to_list() == [expected]
    schema = batches.created[0][0]['params']['output_config']['format']['schema']
    assert {'adverse_events', 'footnotes', 'scope_statements'} <= set(schema['properties'])


def test_extract_v8_prompt_rules() -> None:
    prompt = load_prompt('extract_v8')
    phrases = (
        'table_number',
        'row_marks',
        'term_as_written',
        'footnotes',
        'capecitabine monotherapy',
        'SPRYCEL used as single-agent therapy',
        'palonosetron alone',
        'patient_population',
        'retinal photocoagulation',
        'Grade ≥ 3 of',
        'scope_statements',
        'following text',
        'The evidence_quote must contain the adverse event term',
        'led to discontinuation',
        'whole sentence',
    )
    for phrase in phrases:
        assert phrase in prompt


def test_extract_v8_keeps_the_v7_quote_rules() -> None:
    v8 = load_prompt('extract_v8')
    quote_rules = [line for line in load_prompt('extract_v7').splitlines() if 'evidence_quote' in line]

    assert quote_rules
    for rule in quote_rules:
        assert rule in v8


def test_extract_units_quarter_attempt_names(tmp_path: Path) -> None:
    extract_units(
        UNITS,
        run=1,
        store_uri=str(tmp_path / 'store'),
        snapshot='v1',
        config=_config(tmp_path),
        client=_client(FakeBatches()),
        attempt=4,
    )

    assert [p.name.endswith('-run1-quarter.json') for p in (tmp_path / 'store' / 'batches').iterdir()] == [True]
    records = read_records(str(tmp_path / 'store' / 'side_effects_extract'), _config(tmp_path), pl.String())
    assert sorted(records['text'].to_list()) == ['u1|run=1|attempt=4', 'u2|run=1|attempt=4']


def test_extract_units_half_attempt_names(tmp_path: Path) -> None:
    batches = FakeBatches()

    extract_units(
        UNITS,
        run=1,
        store_uri=str(tmp_path / 'store'),
        snapshot='v1',
        config=_config(tmp_path),
        client=_client(batches),
        attempt=3,
    )

    assert [p.name.endswith('-run1-half.json') for p in (tmp_path / 'store' / 'batches').iterdir()] == [True]
    records = read_records(str(tmp_path / 'store' / 'side_effects_extract'), _config(tmp_path), pl.String())
    assert sorted(records['text'].to_list()) == ['u1|run=1|attempt=3', 'u2|run=1|attempt=3']
