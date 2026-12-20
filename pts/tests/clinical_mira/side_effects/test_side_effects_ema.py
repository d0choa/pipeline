import dataclasses
import hashlib
import itertools
import json
import shutil
from datetime import UTC, date, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import polars as pl
import pytest
import yaml
from otter.config.model import Config

from pts.transformers.clinical_mira import side_effects_ema as module
from pts.transformers.clinical_mira.moa.claude import custom_id
from pts.transformers.clinical_mira.record_store import ComputeAborted
from pts.transformers.clinical_mira.side_effects import extract
from pts.transformers.clinical_mira.side_effects.layers import units_frame
from pts.transformers.clinical_mira.side_effects.scopes import LEVELS
from pts.transformers.clinical_mira.side_effects.units import Unit, build_units, half_units
from pts.transformers.clinical_mira.side_effects_ema import SideEffectsEmaSettings, stage_side_effects
from pts.transformers.clinical_mira.staged_outputs import SIDE_EFFECTS_EMA, SIDE_EFFECTS_EMA_ATTRIBUTION
from pts.transformers.clinical_mira.staging_errors import ComputeTooLarge

FIXTURES = Path(__file__).parent / 'fixtures'
TABLES = ('summary', 'rejected', 'contexts', 'dropped', 'products')
TEST_PARAMS = {**SIDE_EFFECTS_EMA.params, 'judge_sample_share': 1.0}
EXTRACTION = {
    'adverse_events': [
        {
            'adverse_event': 'headache',
            'term_canonical': None,
            'assertion': 'observed',
            'contexts': [{'frequency_word': 'common', 'evidence_quote': 'headache', 'source': 'clinical_trial'}],
        }
    ]
}


INDICATION = {'combination_only': False, 'regimen': None, 'partners': []}


def _is_indication(requests: list[dict]) -> bool:
    return '\n\nSection 4.1:\n' in requests[0]['params']['messages'][0]['content'][-1]['text']


class FakeBatches:
    """Message Batches stand-in: every extraction names headache, every judge question gets ``yes``.

    Every 4.1 read answers ``INDICATION`` and is not an extraction batch.

    Extraction batches from the ``errored_from``-th on fail with a transient error. A record text in ``capped`` stops
    at ``max_tokens``; one in ``by_text`` gets its own extraction. The first ``judge_no`` judge questions get ``no``.
    """

    def __init__(
        self,
        extraction: dict = EXTRACTION,
        by_extraction_batch: dict[int, dict] | None = None,
        errored_from: int | None = None,
        capped: set[str] | None = None,
        by_text: dict[str, dict] | None = None,
        judge_no: int = 0,
    ) -> None:
        self.judge_no = judge_no
        self.created: list[list[dict]] = []
        self.extraction = extraction
        self.by_extraction_batch = by_extraction_batch or {}
        self.errored_from = errored_from
        self.extraction_batches: list[int] = []
        self.capped = {custom_id(text) for text in capped or ()}
        self.by_text = {custom_id(text): answer for text, answer in (by_text or {}).items()}

    def create(self, *, requests: list[dict]) -> SimpleNamespace:
        self.created.append(requests)
        return SimpleNamespace(id=f'batch_{len(self.created)}', processing_status='ended')

    def retrieve(self, batch_id: str) -> SimpleNamespace:
        return SimpleNamespace(id=batch_id, processing_status='ended', request_counts=SimpleNamespace(processing=0))

    def results(self, batch_id: str):
        number = int(batch_id.split('_')[1])
        requests = self.created[number - 1]
        judging = requests[0]['params']['messages'][0]['content'][-1]['text'].startswith('Does this page')
        indicating = _is_indication(requests)
        if not judging and not indicating and number not in self.extraction_batches:
            self.extraction_batches.append(number)
        extraction = self.extraction
        errored = False
        if not judging and not indicating:
            order = self.extraction_batches.index(number) + 1
            extraction = self.by_extraction_batch.get(order, extraction)
            errored = self.errored_from is not None and order >= self.errored_from
        for request in requests:
            if judging and self.judge_no > 0:
                self.judge_no -= 1
                verdict = 'no'
            else:
                verdict = 'yes'
            if errored:
                error = SimpleNamespace(type='error', error=SimpleNamespace(type='overloaded_error'))
                result = SimpleNamespace(type='errored', error=error)
                yield SimpleNamespace(custom_id=request['custom_id'], result=result)
                continue
            if judging:
                answer = {'verdict': verdict, 'reason': 'Stated.'}
            elif indicating:
                answer = INDICATION
            else:
                answer = self.by_text.get(request['custom_id'], extraction)
            message = SimpleNamespace(
                stop_reason='max_tokens' if request['custom_id'] in self.capped else 'end_turn',
                content=[SimpleNamespace(type='text', text=json.dumps(answer))],
                usage=SimpleNamespace(
                    input_tokens=10, output_tokens=5, cache_read_input_tokens=0, cache_creation_input_tokens=0
                ),
            )
            yield SimpleNamespace(
                custom_id=request['custom_id'], result=SimpleNamespace(type='succeeded', message=message)
            )


def _client(batches: FakeBatches) -> Any:
    return SimpleNamespace(messages=SimpleNamespace(batches=batches))


@pytest.fixture(autouse=True)
def _distinct_run_ids(monkeypatch: pytest.MonkeyPatch) -> None:
    """Give each run a distinct id, as the second-resolution clock does between real runs."""
    counter = itertools.count()
    monkeypatch.setattr(extract, 'new_run_id', lambda snapshot: f'{snapshot}-{next(counter)}')


def _manifest_row(number: str, pdf: str, status: str = 'downloaded') -> dict:
    return {
        'emaProductNumber': number,
        'medicineName': number,
        'activeSubstance': 'x',
        'inn': 'x',
        'atc': 'X01',
        'generic': False,
        'biosimilar': False,
        'documentUrl': f'https://www.ema.europa.eu/{pdf}',
        'documentDate': '2026-01-02',
        'revisionNumber': 3,
        'pdfPath': f'input/ema/pdf/{pdf}',
        'status': status,
    }


ROWS = [
    _manifest_row('EMEA/H/C/000002', 'two_smpcs.pdf'),  # two Xarelto strengths with one 4.8 text: 5 units
    _manifest_row('EMEA/H/C/000001', 'vaxchora_4_8.pdf'),
    _manifest_row('EMEA/H/C/000003', 'no_section.pdf'),
    _manifest_row('EMEA/H/C/000004', 'missing.pdf', status='failed'),
]


def _source(tmp_path: Path, rows: list[dict] = ROWS) -> dict[str, str]:
    manifest = tmp_path / 'input' / 'ema' / 'manifest.jsonl'
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(''.join(json.dumps(row) + '\n' for row in rows))
    return {'manifest': str(manifest), 'pdf_dir': str(FIXTURES)}


def _settings(tmp_path: Path, **overrides: Any) -> SideEffectsEmaSettings:
    return SideEffectsEmaSettings.model_validate({
        'store_uri': str(tmp_path / 'store'),
        'snapshot': 'v1',
        'judge_sample_share': 1.0,
        **overrides,
    })


def _config(tmp_path: Path) -> Config:
    return Config(step='test', steps=['test'], work_path=tmp_path / 'work')


def _stage(tmp_path: Path, batches: FakeBatches | None, **overrides: Any) -> dict[str, Any]:
    return stage_side_effects(
        _source(tmp_path),
        str(tmp_path / 'side_effects'),
        _settings(tmp_path, **overrides),
        _config(tmp_path),
        client=_client(batches) if batches else None,
    )


def _strings(frame: pl.DataFrame) -> list[str]:
    values = []
    for column in frame.columns:
        dtype = frame[column].dtype
        if dtype == pl.String:
            values += frame[column].drop_nulls().to_list()
        elif dtype == pl.List(pl.String):
            values += frame[column].explode().drop_nulls().to_list()
    return values


def test_end_to_end_with_fake_client(tmp_path: Path) -> None:
    stats = _stage(tmp_path, FakeBatches())

    root = tmp_path / 'side_effects' / stats['tag']
    for table in TABLES:
        assert (root / table / 'data.parquet').exists()
        assert (root / table / 'metadata.json').exists()
    metadata = {table: json.loads((root / table / 'metadata.json').read_text()) for table in TABLES}
    assert [metadata[table].pop('table') for table in TABLES] == list(TABLES)
    shared = metadata['summary']
    assert all(m == shared for m in metadata.values())
    assert shared['kind'] == 'side_effects_ema'
    assert shared['attribution'] == SIDE_EFFECTS_EMA_ATTRIBUTION
    assert shared['tag'] == stats['tag'] == SIDE_EFFECTS_EMA.tag(TEST_PARAMS, None)
    assert shared['counts']['products'] == {'extracted': 2, 'no_section': 1, 'failed': 1}

    frames = {table: pl.read_parquet(root / table / 'data.parquet') for table in TABLES}
    summary = frames['summary']
    assert summary.height > 0
    assert set(summary['emaProductNumber']) == {'EMEA/H/C/000001', 'EMEA/H/C/000002'}
    assert summary['adverseEvent'].unique().to_list() == ['headache']
    assert summary['judgeVerdict'].to_list() == ['yes'] * summary.height
    assert frames['rejected'].height == 0
    assert frames['rejected'].schema == summary.schema
    assert summary['documentUrl'].str.starts_with('https://www.ema.europa.eu/').all()
    for column in ('emaProductNumber', 'smpcId', 'documentUrl', 'documentDate', 'page', 'evidenceQuote', 'unitKeys'):
        assert column in frames['contexts'].columns
    assert 'unitKeys' in summary.columns
    assert summary.schema['manifestationOf'] == pl.List(pl.String)
    assert frames['dropped'].height > 0

    products = frames['products'].sort('emaProductNumber')
    assert products['emaProductNumber'].to_list() == [
        'EMEA/H/C/000001',
        'EMEA/H/C/000002',
        'EMEA/H/C/000003',
        'EMEA/H/C/000004',
    ]
    assert products['status'].to_list() == ['extracted', 'extracted', 'no_section', 'failed']
    assert products['units'].to_list() == [2, 5, 0, 0]
    assert products['error'].to_list() == [None, None, None, 'download: failed']

    for table, frame in frames.items():
        assert not any('meddra' in c.lower() for c in frame.columns), table
        assert not any('meddra' in v.lower() for v in _strings(frame)), table
    assert 'meddra' not in json.dumps(metadata).lower()


def test_rerun_publishes_nothing_new(tmp_path: Path) -> None:
    first = _stage(tmp_path, FakeBatches())
    batches = FakeBatches()

    second = _stage(tmp_path, batches)

    assert first['published'] is True
    assert second['published'] is False
    assert batches.created == []
    assert second['tag'] == first['tag']


def test_max_products_takes_the_first_downloaded_products(tmp_path: Path) -> None:
    stats = _stage(tmp_path, FakeBatches(), max_products=1)

    products = pl.read_parquet(tmp_path / 'side_effects' / stats['tag'] / 'products' / 'data.parquet')
    assert products['emaProductNumber'].to_list() == ['EMEA/H/C/000001']
    assert stats['tag'] == SIDE_EFFECTS_EMA.tag(TEST_PARAMS, 1)


def test_unreadable_pdf_is_a_failed_product(tmp_path: Path) -> None:
    (tmp_path / 'pdf').mkdir()
    (tmp_path / 'pdf' / 'broken.pdf').write_bytes(b'not a pdf')
    rows = [_manifest_row('EMEA/H/C/000009', 'broken.pdf')]

    stats = stage_side_effects(
        {**_source(tmp_path, rows), 'pdf_dir': str(tmp_path / 'pdf')},
        str(tmp_path / 'side_effects'),
        _settings(tmp_path),
        _config(tmp_path),
        client=_client(FakeBatches()),
    )

    products = pl.read_parquet(tmp_path / 'side_effects' / stats['tag'] / 'products' / 'data.parquet')
    assert products['status'].to_list() == ['failed']
    assert products['error'][0]


def test_products_sharing_a_pdf_share_its_extractions(tmp_path: Path) -> None:
    rows = [ROWS[1], _manifest_row('EMEA/H/C/000005', 'vaxchora_4_8.pdf')]
    off_page = {**EXTRACTION['adverse_events'][0], 'adverse_event': 'fever'}
    off_page['contexts'] = [{**off_page['contexts'][0], 'evidence_quote': 'fever in every patient'}]
    batches = FakeBatches({'adverse_events': [*EXTRACTION['adverse_events'], off_page]})

    stats = stage_side_effects(
        _source(tmp_path, rows),
        str(tmp_path / 'side_effects'),
        _settings(tmp_path),
        _config(tmp_path),
        client=_client(batches),
    )

    root = tmp_path / 'side_effects' / stats['tag']
    extraction_requests = [
        r for batch in batches.created if not _is_indication(batch) for r in batch if 'Does this page' not in str(r)
    ]
    assert len(extraction_requests) == 2 * 3
    summary = pl.read_parquet(root / 'summary' / 'data.parquet')
    assert summary['emaProductNumber'].to_list() == ['EMEA/H/C/000001', 'EMEA/H/C/000005']
    # the second page's quote is on its context page: both units ground one context, on page 5
    contexts = pl.read_parquet(root / 'contexts' / 'data.parquet')
    assert contexts['emaProductNumber'].to_list() == ['EMEA/H/C/000001', 'EMEA/H/C/000005']
    assert contexts['page'].to_list() == [5, 5]
    assert contexts['unitKeys'].list.len().to_list() == [2, 2]
    dropped = pl.read_parquet(root / 'dropped' / 'data.parquet')
    assert dropped['adverseEvent'].unique().to_list() == ['fever']
    assert dropped.height == 2 * 2 * 3  # products, units, runs
    assert not dropped.is_duplicated().any()


def test_duplicate_product_in_the_manifest_fails(tmp_path: Path) -> None:
    rows = [ROWS[1], ROWS[1]]

    with pytest.raises(ValueError, match='EMEA/H/C/000001'):
        stage_side_effects(
            _source(tmp_path, rows),
            str(tmp_path / 'side_effects'),
            _settings(tmp_path),
            _config(tmp_path),
            client=_client(FakeBatches()),
        )


def test_max_compute_aborts_before_any_batch(tmp_path: Path) -> None:
    batches = FakeBatches()

    with pytest.raises(ComputeTooLarge, match='21'):
        _stage(tmp_path, batches, max_compute=10)
    assert batches.created == []


def test_max_judge_caps_the_judge_batch_and_records_it(tmp_path: Path) -> None:
    batches = FakeBatches()

    stats = _stage(tmp_path, batches, max_judge=1)

    judge_requests = [r for batch in batches.created for r in batch if 'Does this page' in str(r)]
    assert len(judge_requests) == 1
    root = tmp_path / 'side_effects' / stats['tag']
    summary = pl.read_parquet(root / 'summary' / 'data.parquet')
    assert summary['judgeVerdict'].to_list().count('yes') == 1
    assert summary['judgeVerdict'].null_count() == summary.height - 1
    judge_meta = json.loads((root / 'summary' / 'metadata.json').read_text())['judge']
    assert judge_meta == {'max_judge': 1, 'selected': 2, 'judged': 1, 'dropped_by_cap': 1}
    assert stats['judged'] == 1


def test_max_judge_zero_judges_nothing(tmp_path: Path) -> None:
    stats = _stage(tmp_path, FakeBatches(), max_judge=0)

    summary = pl.read_parquet(tmp_path / 'side_effects' / stats['tag'] / 'summary' / 'data.parquet')
    assert summary['judgeVerdict'].null_count() == summary.height


def test_unset_workspace_aborts_before_any_batch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv('SE_TEST_WORKSPACE', raising=False)

    with pytest.raises(ComputeAborted, match='SE_TEST_WORKSPACE'):
        _stage(tmp_path, None, workspace_id_env='SE_TEST_WORKSPACE')


def test_extraction_settings_default_to_the_extraction_constants() -> None:
    fields = SideEffectsEmaSettings.model_fields
    assert fields['extract_prompt'].default == extract.EXTRACT_PROMPT
    assert fields['extract_effort'].default == extract.EXTRACT_EFFORT


def test_config_step_names_the_transformer_and_its_paths() -> None:
    config = yaml.safe_load((Path(__file__).parents[3] / 'config.yaml').read_text())
    (task,) = config['steps']['side_effects_ema']

    assert task['transformer'] == 'clinical_mira.side_effects_ema'
    assert task['source'] == {'manifest': 'input/ema/manifest.jsonl', 'pdf_dir': 'input/ema/pdf'}
    assert task['destination'] == {'side_effects': 'side_effects'}
    SideEffectsEmaSettings.model_validate(task['settings'])
    assert callable(module.side_effects_ema)


def _unquoted(n: int, total: int) -> dict:
    contexts = [
        {'frequency_word': 'common', 'evidence_quote': None if i < n else 'headache', 'source': 'clinical_trial'}
        for i in range(total)
    ]
    return {
        'adverse_events': [
            {'adverse_event': 'headache', 'term_canonical': None, 'assertion': 'observed', 'contexts': contexts}
        ]
    }


def test_retry_is_one_shot_and_cached(tmp_path: Path) -> None:
    batches = FakeBatches(by_extraction_batch={1: _unquoted(6, 10)})

    stats = _stage(tmp_path, batches)

    assert stats['retried'] == 7
    extraction_batches = [batches.created[n - 1] for n in batches.extraction_batches]
    assert len(extraction_batches) == 4
    assert len(extraction_batches[3]) == 7
    assert all(r['custom_id'] != extraction_batches[0][0]['custom_id'] for r in extraction_batches[3])
    root = tmp_path / 'side_effects' / stats['tag']
    metadata = json.loads((root / 'summary' / 'metadata.json').read_text())
    assert metadata['counts']['retried'] == 7
    contexts = pl.read_parquet(root / 'contexts' / 'data.parquet')
    assert contexts.height > 0
    assert (contexts['agreement'] == 1.0).all()
    created = len(batches.created)

    again = _stage(tmp_path, batches)

    assert len(batches.created) == created
    assert again['retried'] == 7
    assert again['published'] is False


def test_retry_that_is_still_unquoted_is_kept_without_a_third_attempt(tmp_path: Path) -> None:
    bad = _unquoted(6, 10)
    batches = FakeBatches(by_extraction_batch={1: bad, 4: bad})

    stats = _stage(tmp_path, batches)

    assert stats['retried'] == 7
    assert len(batches.extraction_batches) == 4
    created = len(batches.created)
    _stage(tmp_path, batches)
    assert len(batches.created) == created


def test_retry_over_max_compute_aborts_before_publishing(tmp_path: Path) -> None:
    batches = FakeBatches(by_extraction_batch={1: _unquoted(6, 10)})

    with pytest.raises(ComputeTooLarge, match='max_compute 21'):
        _stage(tmp_path, batches, max_compute=21)
    assert len(batches.extraction_batches) == 3
    assert not (tmp_path / 'side_effects').exists()

    stats = _stage(tmp_path, batches, max_compute=28)

    assert stats['retried'] == 7 and stats['published'] is True
    assert len(batches.extraction_batches) == 4


def test_retry_without_output_keeps_the_first_attempt(tmp_path: Path) -> None:
    batches = FakeBatches(by_extraction_batch={1: _unquoted(6, 10)}, errored_from=4)

    stats = _stage(tmp_path, batches)

    assert len(batches.extraction_batches) > 3
    assert stats['retried'] == 0
    contexts = pl.read_parquet(tmp_path / 'side_effects' / stats['tag'] / 'contexts' / 'data.parquet')
    # the first attempt's quoted contexts of run 1 are kept, not lost to the failed retry
    assert sorted(contexts['agreement'].unique().to_list()) == [1.0]
    products = pl.read_parquet(tmp_path / 'side_effects' / stats['tag'] / 'products' / 'data.parquet')
    assert products.filter(pl.col('units') > 0)['status'].to_list() == ['extracted', 'extracted']


def test_capped_retry_is_not_pending_on_rerun(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A retry stopped at max_tokens is final: a rerun at max_compute 0 computes nothing and keeps the first attempt."""
    units = build_units((FIXTURES / 'vaxchora_4_8.pdf').read_bytes(), 'EMEA/H/C/000001')
    batches = FakeBatches(by_extraction_batch={1: _unquoted(6, 10)}, capped={extract.record_text(units[0], 1, 2)})
    first = _stage_capped(tmp_path, batches)
    assert first['retried'] == len(units) - 1
    shutil.rmtree(tmp_path / 'side_effects')
    monkeypatch.delenv('SE_TEST_WORKSPACE', raising=False)

    stats = _stage_capped(tmp_path, batches, max_compute=0, workspace_id_env='SE_TEST_WORKSPACE')

    assert stats['retried'] == len(units) - 1
    assert stats['published'] is True


def _canonical(term: str | None) -> dict:
    return {'adverse_events': [{**EXTRACTION['adverse_events'][0], 'term_canonical': term}]}


def _published_summary(tmp_path: Path, stats: dict[str, Any]) -> tuple[pl.DataFrame, dict]:
    root = tmp_path / 'side_effects' / stats['tag'] / 'summary'
    return pl.read_parquet(root / 'data.parquet'), json.loads((root / 'metadata.json').read_text())


def test_canonical_term_in_one_run_keeps_one_summary_row_per_event(tmp_path: Path) -> None:
    stats = _stage(tmp_path, FakeBatches(by_extraction_batch={1: _canonical('Headache')}))

    summary, metadata = _published_summary(tmp_path, stats)
    assert summary.height == summary.select('emaProductNumber', 'adverseEvent').n_unique()
    assert (summary['agreement'] == 1.0).all()
    assert metadata['counts']['summary'] == summary.height


def test_judge_join_is_one_to_one_when_runs_name_different_canonical_terms(tmp_path: Path) -> None:
    batches = FakeBatches(by_extraction_batch={1: _canonical('Cephalalgia'), 2: _canonical('Head pain')})

    stats = _stage(tmp_path, batches)

    summary, metadata = _published_summary(tmp_path, stats)
    assert 'eventKey' not in summary.columns
    assert not summary.is_duplicated().any()
    assert summary.height == 2 * 2  # two products, two canonical keys each (run 3 takes the first of the modes)
    assert metadata['counts']['summary'] == summary.height
    assert summary['judgeVerdict'].drop_nulls().len() == metadata['counts']['judged']


def _capped_page() -> tuple[Any, Any]:
    """The vaxchora unit with a context page (page 6), and its two halves."""
    unit = build_units((FIXTURES / 'vaxchora_4_8.pdf').read_bytes(), 'EMEA/H/C/000001')[1]
    return unit, half_units(unit)


def _event(term: str, quote: str) -> dict:
    context = {'frequency_word': 'common', 'evidence_quote': quote, 'source': 'clinical_trial'}
    return {
        'adverse_events': [
            {'adverse_event': term, 'term_canonical': None, 'assertion': 'observed', 'contexts': [context]}
        ]
    }


def _stage_capped(tmp_path: Path, batches: FakeBatches, **overrides: Any) -> dict[str, Any]:
    return stage_side_effects(
        _source(tmp_path, [ROWS[1]]),
        str(tmp_path / 'side_effects'),
        _settings(tmp_path, **overrides),
        _config(tmp_path),
        client=_client(batches),
    )


def _read(tmp_path: Path, stats: dict[str, Any], table: str) -> pl.DataFrame:
    return pl.read_parquet(tmp_path / 'side_effects' / stats['tag'] / table / 'data.parquet')


def test_capped_unit_run_retried_as_halves(tmp_path: Path) -> None:
    unit, (first, second) = _capped_page()
    batches = FakeBatches(
        capped={extract.record_text(unit, 1)},
        by_text={
            extract.record_text(first, 1, 3): _event('headache', 'headache'),
            extract.record_text(second, 1, 3): _event('vomiting', 'vomiting (3.8% vs 0.2%)'),
        },
    )

    stats = _stage_capped(tmp_path, batches)

    assert stats['halved'] == 1
    assert stats['products'] == {'extracted': 1, 'no_section': 0, 'failed': 0}
    contexts = _read(tmp_path, stats, 'contexts')
    vomiting = contexts.filter(pl.col('adverseEvent') == 'vomiting')
    assert vomiting['page'].to_list() == [unit.page]
    assert vomiting['unitKeys'].to_list() == [[unit.unit_key]]
    assert vomiting['agreement'].to_list() == [pytest.approx(1 / 3)]
    metadata = json.loads((tmp_path / 'side_effects' / stats['tag'] / 'summary' / 'metadata.json').read_text())
    assert metadata['counts']['halved'] == 1


def _revision(settings: SideEffectsEmaSettings) -> str:
    metadata = SIDE_EFFECTS_EMA.metadata(
        settings.params(), settings.max_products, settings.extract_effort, settings.extract_prompt
    )
    return metadata['model_revisions'][SIDE_EFFECTS_EMA.model]


def test_capped_unit_with_stored_halves_is_not_pending(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A rerun with no client and no workspace: the capped unit-run's halves are stored, so nothing is to compute."""
    unit, (first, second) = _capped_page()
    by_text = {
        extract.record_text(first, 1, 3): _event('headache', 'headache'),
        extract.record_text(second, 1, 3): _event('vomiting', 'vomiting (3.8% vs 0.2%)'),
    }
    _stage_capped(tmp_path, FakeBatches(capped={extract.record_text(unit, 1)}, by_text=by_text))
    shutil.rmtree(tmp_path / 'side_effects')
    monkeypatch.delenv('SE_TEST_WORKSPACE', raising=False)
    settings = _settings(tmp_path, max_compute=0, workspace_id_env='SE_TEST_WORKSPACE')
    units = build_units((FIXTURES / 'vaxchora_4_8.pdf').read_bytes(), 'EMEA/H/C/000001')
    revision = _revision(settings)

    assert module._pending(units, settings.runs, settings.store_uri, revision, _config(tmp_path)) == 0
    stats = stage_side_effects(
        _source(tmp_path, [ROWS[1]]), str(tmp_path / 'side_effects'), settings, _config(tmp_path), client=None
    )
    assert stats['halved'] == 1


def test_capped_unit_with_a_capped_half_without_quarters_is_pending(tmp_path: Path) -> None:
    """Tecvayli p18: half 1 ok, half 2 stopped at max_tokens. Half 2's quarters are still to compute."""
    unit, (first, second) = _capped_page()
    settings = _settings(tmp_path)
    batches = FakeBatches(capped={extract.record_text(unit, 1), extract.record_text(second, 1, 3)})
    for part, attempt in ((unit, 1), (first, 3), (second, 3)):
        extract.extract_units(
            [part],
            run=1,
            attempt=attempt,
            store_uri=settings.store_uri,
            snapshot='v1',
            config=_config(tmp_path),
            client=_client(batches),
        )
    revision = _revision(settings)

    assert module._pending([unit], 1, settings.store_uri, revision, _config(tmp_path)) == 1


def _quarter_answers(unit: Any) -> tuple[set[str], dict[str, dict]]:
    """Run 1 of ``unit`` and its half 2 stop at max_tokens; half 1 and half 2's quarters each name one event."""
    first, second = half_units(unit)
    upper, lower = half_units(second)
    capped = {extract.record_text(unit, 1), extract.record_text(second, 1, 3)}
    by_text = {
        extract.record_text(first, 1, 3): _event('headache', 'headache'),
        extract.record_text(upper, 1, 4): _event('vomiting', 'vomiting (3.8% vs 0.2%)'),
        extract.record_text(lower, 1, 4): _event('diarrhoea', 'diarrhoea'),
    }
    return capped, by_text


def test_capped_half_split_into_quarters(tmp_path: Path) -> None:
    unit, (_, second) = _capped_page()
    capped, by_text = _quarter_answers(unit)
    batches = FakeBatches(capped=capped, by_text=by_text)

    stats = _stage_capped(tmp_path, batches)

    assert stats['products'] == {'extracted': 1, 'no_section': 0, 'failed': 0}
    assert stats['halved'] == 1
    assert stats['quartered'] == 1
    contexts = _read(tmp_path, stats, 'contexts').filter(pl.col('adverseEvent').is_in(['vomiting', 'diarrhoea']))
    assert sorted(contexts['adverseEvent'].to_list()) == ['diarrhoea', 'vomiting']
    assert contexts['unitKeys'].to_list() == [[unit.unit_key]] * 2
    assert contexts['agreement'].to_list() == [pytest.approx(1 / 3)] * 2
    quarter_ids = {custom_id(extract.record_text(q, 1, 4)) for q in half_units(second)}
    sent = [r['custom_id'] for requests in batches.created for r in requests]
    assert sorted(i for i in sent if i in quarter_ids) == sorted(quarter_ids)
    metadata = json.loads((tmp_path / 'side_effects' / stats['tag'] / 'summary' / 'metadata.json').read_text())
    assert metadata['counts']['quartered'] == 1


def test_quarters_merge_in_page_order(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    unit, _ = _capped_page()
    capped, by_text = _quarter_answers(unit)
    merged = []
    merge_parts = module.merge_parts
    monkeypatch.setattr(module, 'merge_parts', lambda parts, schema: merged.append(parts) or merge_parts(parts, schema))

    _stage_capped(tmp_path, FakeBatches(capped=capped, by_text=by_text))

    [parts] = merged
    # half 1, then half 2's quarters
    assert [json.loads(part)['adverse_events'][0]['adverse_event'] for part in parts] == [
        'headache',
        'vomiting',
        'diarrhoea',
    ]


def test_capped_quarter_fails_product(tmp_path: Path) -> None:
    unit, (_, second) = _capped_page()
    capped, by_text = _quarter_answers(unit)
    upper, _ = half_units(second)
    capped.add(extract.record_text(upper, 1, 4))

    stats = _stage_capped(tmp_path, FakeBatches(capped=capped, by_text=by_text))

    assert stats['halved'] == 0
    assert stats['quartered'] == 1
    assert stats['products'] == {'extracted': 0, 'no_section': 0, 'failed': 1}
    products = _read(tmp_path, stats, 'products')
    assert products['status'].to_list() == ['failed']
    assert products['error'].to_list() == ['max_tokens']


def test_quartered_unit_not_pending_on_rerun(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A rerun with no client and no workspace: every leaf is stored, one quarter capped at the last depth."""
    unit, (_, second) = _capped_page()
    capped, by_text = _quarter_answers(unit)
    upper, _ = half_units(second)
    capped.add(extract.record_text(upper, 1, 4))
    _stage_capped(tmp_path, FakeBatches(capped=capped, by_text=by_text))
    shutil.rmtree(tmp_path / 'side_effects')
    monkeypatch.delenv('SE_TEST_WORKSPACE', raising=False)
    settings = _settings(tmp_path, max_compute=0, workspace_id_env='SE_TEST_WORKSPACE')
    units = build_units((FIXTURES / 'vaxchora_4_8.pdf').read_bytes(), 'EMEA/H/C/000001')
    revision = _revision(settings)

    assert module._pending(units, settings.runs, settings.store_uri, revision, _config(tmp_path)) == 0
    stats = stage_side_effects(
        _source(tmp_path, [ROWS[1]]), str(tmp_path / 'side_effects'), settings, _config(tmp_path), client=None
    )
    assert stats['quartered'] == 1
    assert stats['products'] == {'extracted': 0, 'no_section': 0, 'failed': 1}


def test_quarters_count_towards_max_compute(tmp_path: Path) -> None:
    unit, _ = _capped_page()
    units = build_units((FIXTURES / 'vaxchora_4_8.pdf').read_bytes(), 'EMEA/H/C/000001')
    capped, by_text = _quarter_answers(unit)
    batches = FakeBatches(capped=capped, by_text=by_text)
    first_pass, halves, quarters = 3 * len(units), 2, 2

    with pytest.raises(ComputeTooLarge, match='quarter-page'):
        _stage_capped(tmp_path, batches, max_compute=first_pass + halves + quarters - 1)
    assert not (tmp_path / 'side_effects').exists()

    stats = _stage_capped(tmp_path, batches, max_compute=first_pass + halves + quarters)

    assert stats['quartered'] == 1
    assert stats['published'] is True


def test_capped_unit_without_stored_halves_is_pending(tmp_path: Path) -> None:
    unit, _ = _capped_page()
    settings = _settings(tmp_path)
    # only the first attempt is stored, cut short at max_tokens
    batches = FakeBatches(capped={extract.record_text(unit, 1)})
    extract.extract_units(
        [unit], run=1, store_uri=settings.store_uri, snapshot='v1', config=_config(tmp_path), client=_client(batches)
    )
    revision = _revision(settings)

    assert module._pending([unit], 1, settings.store_uri, revision, _config(tmp_path)) == 1


def test_half_retry_still_capped_is_quartered(tmp_path: Path) -> None:
    unit, (first, _) = _capped_page()
    batches = FakeBatches(capped={extract.record_text(unit, 1), extract.record_text(first, 1, 3)})

    stats = _stage_capped(tmp_path, batches)

    assert stats['halved'] == 1
    assert stats['quartered'] == 1
    assert stats['products'] == {'extracted': 1, 'no_section': 0, 'failed': 0}


def test_halves_merge_duplicate_event_once(tmp_path: Path) -> None:
    unit, (first, second) = _capped_page()
    both = _event('vomiting', 'vomiting (3.8% vs 0.2%)')
    batches = FakeBatches(
        capped={extract.record_text(unit, 1)},
        by_text={extract.record_text(first, 1, 3): both, extract.record_text(second, 1, 3): both},
    )

    stats = _stage_capped(tmp_path, batches)

    vomiting = _read(tmp_path, stats, 'contexts').filter(pl.col('adverseEvent') == 'vomiting')
    assert vomiting.height == 1
    assert vomiting['agreement'].to_list() == [pytest.approx(1 / 3)]


def test_half_retries_count_towards_max_compute(tmp_path: Path) -> None:
    unit, _ = _capped_page()
    batches = FakeBatches(capped={extract.record_text(unit, 1)})

    with pytest.raises(ComputeTooLarge, match='max_compute 6'):
        _stage_capped(tmp_path, batches, max_compute=6)
    assert not (tmp_path / 'side_effects').exists()


def _halves_answer(unit: Any) -> dict[str, dict]:
    first, second = half_units(unit)
    return {
        extract.record_text(first, 1, 3): _event('headache', 'headache'),
        extract.record_text(second, 1, 3): _event('vomiting', 'vomiting (3.8% vs 0.2%)'),
    }


def test_capped_unit_run_stored_by_an_earlier_run_is_halved(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    unit, _ = _capped_page()
    batches = FakeBatches(capped={extract.record_text(unit, 1)}, by_text=_halves_answer(unit))
    with monkeypatch.context() as patched:
        # plan 2d's code: a capped unit-run is not halved
        patched.setattr(module, '_retry_capped', lambda extractions, *_: (extractions, 0, 0))
        first = stage_side_effects(
            _source(tmp_path, [ROWS[1]]),
            str(tmp_path / 'first'),
            _settings(tmp_path),
            _config(tmp_path),
            client=_client(batches),
        )
    assert first['halved'] == 0
    assert first['products'] == {'extracted': 0, 'no_section': 0, 'failed': 1}

    stats = _stage_capped(tmp_path, batches)

    assert stats['halved'] == 1
    assert stats['products'] == {'extracted': 1, 'no_section': 0, 'failed': 0}


def test_capped_text_is_sent_once_per_run(tmp_path: Path) -> None:
    unit, _ = _capped_page()
    capped = custom_id(extract.record_text(unit, 1))
    batches = FakeBatches(capped={extract.record_text(unit, 1)}, by_text=_halves_answer(unit))

    def sent() -> int:
        return sum(r['custom_id'] == capped for requests in batches.created for r in requests)

    stats = _stage_capped(tmp_path, batches)

    assert sent() == 1
    assert stats['halved'] == 1
    halves = {custom_id(text) for text in _halves_answer(unit)}
    assert sum(r['custom_id'] in halves for requests in batches.created for r in requests) == 2
    _stage_capped(tmp_path, batches)
    assert sent() == 1


def test_retries_and_half_retries_count_towards_max_compute(tmp_path: Path) -> None:
    unit, _ = _capped_page()
    units = build_units((FIXTURES / 'vaxchora_4_8.pdf').read_bytes(), 'EMEA/H/C/000001')
    unquoted = {extract.record_text(u, 1): _unquoted(6, 10) for u in units if u.unit_key != unit.unit_key}
    batches = FakeBatches(capped={extract.record_text(unit, 1)}, by_text=unquoted)
    first_pass, retries, halves = 3 * len(units), len(unquoted), 2

    with pytest.raises(ComputeTooLarge, match='half-page'):
        _stage_capped(tmp_path, batches, max_compute=first_pass + retries + halves - 1)

    stats = _stage_capped(tmp_path, batches, max_compute=first_pass + retries + halves)

    assert stats['retried'] == retries
    assert stats['published'] is True


def test_judged_no_rows_rejected(tmp_path: Path) -> None:
    stats = _stage(tmp_path, FakeBatches(judge_no=1))

    root = tmp_path / 'side_effects' / stats['tag']
    summary = pl.read_parquet(root / 'summary' / 'data.parquet')
    rejected = pl.read_parquet(root / 'rejected' / 'data.parquet')
    assert rejected['judgeVerdict'].to_list() == ['no']
    assert 'no' not in summary['judgeVerdict'].to_list()
    assert rejected.schema == summary.schema
    assert stats['rejected'] == 1
    assert stats['summary'] == summary.height
    counts = json.loads((root / 'rejected' / 'metadata.json').read_text())['counts']
    assert counts['rejected'] == 1
    assert counts['summary'] == summary.height


def test_only_product_and_combination_rows_are_judged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    real_summary_frame = module.summary_frame

    def with_a_class_row(*args: Any, **kwargs: Any) -> pl.DataFrame:
        summary = real_summary_frame(*args, **kwargs)
        first = pl.int_range(pl.len()) == 0
        return summary.with_columns(
            attribution=pl.when(first).then(pl.lit('class')).otherwise('attribution'),
            agreement=pl.when(first).then(0.5).otherwise('agreement'),
        )

    monkeypatch.setattr(module, 'summary_frame', with_a_class_row)
    batches = FakeBatches(judge_no=100)

    stats = _stage(tmp_path, batches)

    root = tmp_path / 'side_effects' / stats['tag']
    summary = pl.read_parquet(root / 'summary' / 'data.parquet')
    rejected = pl.read_parquet(root / 'rejected' / 'data.parquet')
    judge_requests = [r for batch in batches.created for r in batch if 'Does this page' in str(r)]
    assert len(judge_requests) == rejected.height
    assert rejected['attribution'].unique().to_list() == ['product']
    assert summary['attribution'].to_list() == ['class']
    assert summary['agreement'].to_list() == [0.5]
    assert summary['judgeVerdict'].to_list() == [None]
    assert summary['judgeReason'].to_list() == [None]


TREATED = {
    'adverse_events': [
        {
            **EXTRACTION['adverse_events'][0],
            'contexts': [
                {**EXTRACTION['adverse_events'][0]['contexts'][0], 'treatment_description': 'the 52 week cohort'}
            ],
        }
    ]
}


class RegimenBatches(FakeBatches):
    """FakeBatches that also answers the main-regimen read and the typing pass, and names each batch's kind."""

    def __init__(self, *args: Any, indication: dict = INDICATION, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.indication = indication

    def kinds(self) -> list[str]:
        names = []
        for batch in self.created:
            text = batch[0]['params']['messages'][0]['content'][-1]['text']
            if text.startswith('Does this page'):
                names.append('judge')
            elif _is_indication(batch):
                names.append('indication')
            elif text.startswith('Active substances:') and 'Treatment:' in text:
                names.append('regtype')
            elif text.startswith('Active substances:'):
                names.append('regimen')
            else:
                names.append('extract')
        return names

    def results(self, batch_id: str):
        number = int(batch_id.split('_')[1])
        kind = self.kinds()[number - 1]
        if kind == 'indication':
            yield from _answered(self.created[number - 1], self.indication)
            return
        if kind not in ('regimen', 'regtype'):
            yield from super().results(batch_id)
            return
        answer = (
            {'has_drug_alone_data': True, 'main_regimen': None, 'partners': [], 'regimen_columns': []}
            if kind == 'regimen'
            else {'regimen_type': 'pooled', 'partners': []}
        )
        yield from _answered(self.created[number - 1], answer)


def _answered(requests: list[dict], answer: dict):
    for request in requests:
        message = SimpleNamespace(
            stop_reason='end_turn',
            content=[SimpleNamespace(type='text', text=json.dumps(answer))],
            usage=SimpleNamespace(
                input_tokens=10, output_tokens=5, cache_read_input_tokens=0, cache_creation_input_tokens=0
            ),
        )
        yield SimpleNamespace(custom_id=request['custom_id'], result=SimpleNamespace(type='succeeded', message=message))


def _stage_ultibro(tmp_path: Path, batches: RegimenBatches | None) -> dict[str, Any]:
    rows = [{**ROWS[1], 'inn': 'indacaterol; glycopyrronium'}]
    return stage_side_effects(
        _source(tmp_path, rows),
        str(tmp_path / 'side_effects'),
        _settings(tmp_path, judge_prose_share=1.0),
        _config(tmp_path),
        client=_client(batches) if batches else None,
    )


def test_snapshot_products_have_substances_and_combination_flag(tmp_path: Path) -> None:
    stats = _stage_ultibro(tmp_path, RegimenBatches(TREATED))

    products = pl.read_parquet(tmp_path / 'side_effects' / stats['tag'] / 'products' / 'data.parquet')
    assert products['activeSubstances'].to_list() == [['indacaterol', 'glycopyrronium']]
    assert products['combinationProduct'].to_list() == [True]
    assert products['hasDrugAloneData'].to_list() == [True]
    for column in ('studiedWith', 'studiedWithPartners', 'regimenColumns', 'regimenReadError'):
        assert column in products.columns


def test_regimen_calls_run_after_contexts_before_summary(tmp_path: Path) -> None:
    batches = RegimenBatches(TREATED)

    stats = _stage_ultibro(tmp_path, batches)

    kinds = batches.kinds()
    assert kinds.index('regimen') > max(i for i, k in enumerate(kinds) if k == 'extract')
    assert kinds.index('regimen') < kinds.index('regtype') < kinds.index('judge')
    root = tmp_path / 'side_effects' / stats['tag']
    metadata = json.loads((root / 'summary' / 'metadata.json').read_text())
    assert metadata['default_filter'] == 'attribution = product'
    assert metadata['counts']['regimen_reads'] == 1
    assert 'regimen_types' in metadata['counts']
    assert set(metadata['counts']['by_attribution']) <= {
        'product',
        'combination',
        'component',
        'other_product',
        'class',
    }
    summary = pl.read_parquet(root / 'summary' / 'data.parquet')
    assert {'attribution', 'frequencyCategoryRegimen'} <= set(summary.columns)


def test_rerun_pays_nothing(tmp_path: Path) -> None:
    _stage_ultibro(tmp_path, RegimenBatches(TREATED))
    batches = RegimenBatches(TREATED)

    _stage_ultibro(tmp_path, batches)

    assert batches.created == []


def test_rerun_pays_nothing_for_the_indication_read(tmp_path: Path) -> None:
    first = RegimenBatches(TREATED)
    _stage_ultibro(tmp_path, first)
    batches = RegimenBatches(TREATED)

    _stage_ultibro(tmp_path, batches)

    assert 'indication' in first.kinds()
    assert batches.created == []


def test_indication_read_runs_after_regimen_read(tmp_path: Path) -> None:
    batches = RegimenBatches(TREATED)

    stats = _stage_ultibro(tmp_path, batches)

    kinds = batches.kinds()
    assert kinds.count('indication') == 1
    assert kinds.index('regimen') < kinds.index('indication') < kinds.index('regtype') < kinds.index('judge')
    root = tmp_path / 'side_effects' / stats['tag']
    products = pl.read_parquet(root / 'products' / 'data.parquet')
    assert products['indicationCombinationOnly'].to_list() == [False]
    for column in ('indicationMonotherapyOnly', 'indicationRegimen', 'indicationPartners', 'indicationReadError'):
        assert column in products.columns
    counts = json.loads((root / 'summary' / 'metadata.json').read_text())['counts']
    assert counts['indication_reads'] == 1
    assert {'widened', 'widened_rows', 'variant_merges'} <= set(counts)
    contexts = pl.read_parquet(root / 'contexts' / 'data.parquet')
    assert {'study', 'variantKey', 'isShadowed'} <= set(contexts.columns)
    summary = pl.read_parquet(root / 'summary' / 'data.parquet')
    entries = summary.select(pl.col('frequencyByPopulation').explode()).unnest('frequencyByPopulation')
    assert {'study', 'outvoted'} <= set(entries.columns)


def test_combination_only_indication_sets_studied_with(tmp_path: Path) -> None:
    myocet = {'combination_only': True, 'regimen': 'with cyclophosphamide', 'partners': ['cyclophosphamide']}

    stats = _stage_ultibro(tmp_path, RegimenBatches(EXTRACTION, indication=myocet))

    products = pl.read_parquet(tmp_path / 'side_effects' / stats['tag'] / 'products' / 'data.parquet')
    assert products['studiedWith'].to_list() == ['with cyclophosphamide']
    assert products['studiedWithPartners'].to_list() == [['cyclophosphamide']]
    assert products['hasDrugAloneData'].to_list() == [False]


def test_products_and_summary_carry_pdf_sha256_and_downloaded_at(tmp_path: Path) -> None:
    pdf = FIXTURES / 'vaxchora_4_8.pdf'
    sha256 = hashlib.sha256(pdf.read_bytes()).hexdigest()
    downloaded = datetime.fromtimestamp(pdf.stat().st_mtime, tz=UTC)

    stats = _stage_ultibro(tmp_path, RegimenBatches(TREATED))

    root = tmp_path / 'side_effects' / stats['tag']
    products = pl.read_parquet(root / 'products' / 'data.parquet')
    summary = pl.read_parquet(root / 'summary' / 'data.parquet')
    assert summary.height > 0
    for frame in (products, summary):
        assert frame.schema['downloadedAt'] == pl.Datetime('us', 'UTC')
        assert frame['pdfSha256'].unique().to_list() == [sha256]
        assert frame['downloadedAt'].unique().to_list() == [downloaded]
    columns = summary.columns
    at = columns.index('documentDate')
    assert columns[at - 1 : at + 3] == ['documentUrl', 'documentDate', 'pdfSha256', 'downloadedAt']


class _InlinePool:
    """A process pool stand-in that maps in this process, so a monkeypatch reaches the reads."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        pass

    def __enter__(self) -> '_InlinePool':
        return self

    def __exit__(self, *args: Any) -> None:
        pass

    def map(self, *args: Any) -> Any:
        return map(*args)


def test_downloaded_at_null_without_mtime(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    stat = module.StorageHandle.stat
    monkeypatch.setattr(module, 'ProcessPoolExecutor', _InlinePool)
    monkeypatch.setattr(module.StorageHandle, 'stat', lambda self: dataclasses.replace(stat(self), mtime=None))

    stats = _stage_ultibro(tmp_path, RegimenBatches(TREATED))

    root = tmp_path / 'side_effects' / stats['tag']
    products = pl.read_parquet(root / 'products' / 'data.parquet')
    summary = pl.read_parquet(root / 'summary' / 'data.parquet')
    assert products['status'].to_list() == ['extracted']
    for frame in (products, summary):
        assert frame['downloadedAt'].null_count() == frame.height
        assert frame['pdfSha256'].null_count() == 0


def test_logic_version_is_16() -> None:
    assert SIDE_EFFECTS_EMA.logic_version == 16


def test_regimen_and_judge_prompts_are_pinned() -> None:
    prompts = Path(module.__file__).parent / 'side_effects' / 'prompts'
    digests = {
        name: hashlib.sha256((prompts / name).read_bytes()).hexdigest()
        for name in (
            'main_regimen.txt',
            'regimen_type.txt',
            'regimen_type_v2.txt',
            'judge.txt',
            'indication.txt',
            'extract_v8.txt',
        )
    }
    assert digests == {
        'main_regimen.txt': 'ab8d44845a3178ef2726ccd7d90e8b04f3b178838fd9ef0310db2409d0cddaf6',
        'regimen_type.txt': 'b6be6b147e74706d98f85ce789410d65fcc6e8a53c8f658b5e3b4fc2c0e85dcf',
        'regimen_type_v2.txt': '6fd4f8ae09306bb869c7182133a04fb4f579f80761986e8657abba8bc7d4eb1d',
        'judge.txt': '15dec5a26b8a2f96ce650bc083df41277bb9c8a26af62c76af9850bd4ee2f8e0',
        'indication.txt': '8caf0fd0a520983233e7bcd23928b759c882b4c3bd2eb97e41df9e249cff7b82',
        'extract_v8.txt': '3a01c75b8675c948007809e35d236d7fe1b810e06ce269050b7635481f364647',
    }, 'a prompt edit needs a logic_version bump (and new digests here)'


def test_unset_workspace_aborts_when_regimen_records_are_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv('ANTHROPIC_GOOGLE_CLOUD_WORKSPACE_ID', raising=False)
    _stage_ultibro(tmp_path, RegimenBatches(TREATED))
    shutil.rmtree(tmp_path / 'store' / 'side_effects_regimen')
    shutil.rmtree(tmp_path / 'work')

    with pytest.raises(ComputeAborted, match='cannot be sent to Claude'):
        _stage_ultibro(tmp_path, None)


def test_confidence_model_changes_the_snapshot_tag():
    plain = SideEffectsEmaSettings(store_uri='gs://b/store', snapshot='s')
    fitted = SideEffectsEmaSettings(store_uri='gs://b/store', snapshot='s', confidence_model={'intercept': -1.0})
    refitted = SideEffectsEmaSettings(store_uri='gs://b/store', snapshot='s', confidence_model={'intercept': -1.5})
    assert plain.params() == SIDE_EFFECTS_EMA.params | {'runs': plain.runs} | {
        k: getattr(plain, k)
        for k in ('judge_sample_share', 'judge_prose_share', 'judge_widened_share', 'judge_sample_reserve')
    }
    tags = {SIDE_EFFECTS_EMA.tag(s.params(), None) for s in (plain, fitted, refitted)}
    assert len(tags) == 3


def test_product_units_pool_keeps_manifest_order_and_errors(tmp_path, monkeypatch):
    pools = []

    class Pool(module.ProcessPoolExecutor):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pools.append(kwargs.get('max_workers', args[0] if args else None))
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(module, 'ProcessPoolExecutor', Pool)
    rows = [
        _manifest_row('EMEA/H/C/000003', 'vaxchora_4_8.pdf'),
        _manifest_row('EMEA/H/C/000001', 'missing.pdf'),
        _manifest_row('EMEA/H/C/000002', 'two_smpcs.pdf'),
        _manifest_row('EMEA/H/C/000004', 'no_section.pdf'),
    ]
    manifest = pl.DataFrame(rows).select('emaProductNumber', 'pdfPath')
    units, errors, reads = module._product_units(manifest, str(FIXTURES), _config(tmp_path))
    expected = [
        *build_units((FIXTURES / 'vaxchora_4_8.pdf').read_bytes(), 'EMEA/H/C/000003'),
        *build_units((FIXTURES / 'two_smpcs.pdf').read_bytes(), 'EMEA/H/C/000002'),
    ]
    assert [(u.ema_product_number, u.unit_key, u.page) for u in units] == [
        (u.ema_product_number, u.unit_key, u.page) for u in expected
    ]
    assert list(errors) == ['EMEA/H/C/000001']
    assert list(reads) == ['EMEA/H/C/000003', 'EMEA/H/C/000002', 'EMEA/H/C/000004']
    assert reads['EMEA/H/C/000002'].pdf_sha256 == hashlib.sha256((FIXTURES / 'two_smpcs.pdf').read_bytes()).hexdigest()
    assert reads['EMEA/H/C/000004'].indication is None
    assert len(pools) == 1  # one pool over the products, read in worker processes


SUSTIVA = {
    **_manifest_row('EMEA/H/C/000249', 'vaxchora_4_8.pdf'),
    'medicineName': 'Sustiva',
    'activeSubstance': 'efavirenz',
    'inn': 'efavirenz',
    'medicineStatus': 'Withdrawn',
    'authorisationDate': '1999-05-28',
    'endDate': '2024-02-01',
}


def test_products_and_summary_carry_medicine_status(tmp_path: Path) -> None:
    rows = [SUSTIVA, _manifest_row('EMEA/H/C/000002', 'two_smpcs.pdf')]

    stats = stage_side_effects(
        _source(tmp_path, rows),
        str(tmp_path / 'side_effects'),
        _settings(tmp_path),
        _config(tmp_path),
        client=_client(RegimenBatches()),
    )

    expected = {
        'EMEA/H/C/000002': (None, None, None),
        'EMEA/H/C/000249': ('Withdrawn', date(1999, 5, 28), date(2024, 2, 1)),
    }
    for table in ('products', 'summary'):
        frame = _read(tmp_path, stats, table)
        assert frame.schema['medicineStatus'] == pl.String
        assert frame.schema['authorisationDate'] == pl.Date
        assert frame.schema['endDate'] == pl.Date
        found = frame.select('emaProductNumber', 'medicineStatus', 'authorisationDate', 'endDate').unique().rows()
        assert {number: tuple(rest) for number, *rest in found} == expected, table


def test_downloaded_at_prefers_manifest(tmp_path: Path) -> None:
    # a PDF copied forward from the previous version: its blob mtime is the copy time
    row = {**ROWS[1], 'downloadSource': 'copied', 'downloadedAt': '2026-12-10T08:15:30.123456+00:00'}

    stats = stage_side_effects(
        _source(tmp_path, [row]),
        str(tmp_path / 'side_effects'),
        _settings(tmp_path),
        _config(tmp_path),
        client=_client(RegimenBatches()),
    )

    first_download = datetime(2026, 12, 10, 8, 15, 30, 123456, tzinfo=UTC)
    for table in ('products', 'summary'):
        frame = _read(tmp_path, stats, table)
        assert frame.schema['downloadedAt'] == pl.Datetime('us', 'UTC')
        assert frame['downloadedAt'].unique().to_list() == [first_download], table


CAPECITABINE_TABLE_5 = 'Table 5 Summary of related ADRs reported in patients treated with capecitabine monotherapy'
CAPECITABINE_STATEMENT = (
    'The following ADRs were associated with the use of capecitabine monotherapy based on a pooled analysis from '
    'clinical safety data'
)
CAPECITABINE_FOOTNOTE = 'Based on post-marketing experience'
CAPECITABINE = {
    'adverse_events': [
        {
            'adverse_event': 'headache',
            'term_canonical': None,
            'assertion': 'observed',
            'contexts': [
                {
                    'frequency_word': 'common',
                    'evidence_quote': 'headache',
                    'source': 'unspecified',
                    'table_location': 'Table 5',
                    'table_number': 'Table 5',
                    'table_caption': CAPECITABINE_TABLE_5,
                },
                {'frequency_word': 'not known', 'evidence_quote': 'headache', 'source': 'postmarketing'},
            ],
        },
        {
            'adverse_event': 'vomiting',
            'term_canonical': None,
            'assertion': 'observed',
            'contexts': [
                {
                    'frequency_word': 'uncommon',
                    'evidence_quote': 'vomiting (3.8% vs 0.2%)',
                    'source': 'unspecified',
                    'table_location': 'Table 5',
                    'table_number': 'Table 5',
                    'table_caption': CAPECITABINE_TABLE_5,
                    'row_marks': ['*', '†'],
                },
            ],
        },
    ],
    'footnotes': [{'marker': '*', 'text': CAPECITABINE_FOOTNOTE, 'table_number': 'Table 5'}],
    'scope_statements': [
        {'text': CAPECITABINE_STATEMENT, 'treatment': None, 'source': 'clinical_trial', 'applies_to': 'section'}
    ],
}


def _stage_capecitabine(tmp_path: Path, batches: FakeBatches) -> dict[str, Any]:
    row = {**ROWS[1], 'medicineName': 'Capecitabine Accord', 'activeSubstance': 'capecitabine', 'inn': 'capecitabine'}
    return stage_side_effects(
        _source(tmp_path, [row]),
        str(tmp_path / 'side_effects'),
        _settings(tmp_path),
        _config(tmp_path),
        client=_client(batches),
    )


def test_summary_headline_traceable(tmp_path: Path) -> None:
    stats = _stage_capecitabine(tmp_path, RegimenBatches(CAPECITABINE))

    contexts = _read(tmp_path, stats, 'contexts').filter(pl.col('adverseEvent') == 'headache')
    by_word = {
        row['frequencyWord']: (row['treatmentFrom'], row['sourceFrom']) for row in contexts.iter_rows(named=True)
    }
    # the caption states the treatment and the section the source of the band; the post-marketing row states its own
    assert by_word == {'common': ('caption', 'section'), 'not known': (None, 'row')}
    summary = _read(tmp_path, stats, 'summary').filter(pl.col('adverseEvent') == 'headache')
    assert summary.select('frequencyCategory', 'treatmentFrom', 'sourceFrom').rows() == [
        ('common', 'caption', 'section')
    ]


def test_structure_counts_in_metadata(tmp_path: Path) -> None:
    unit = build_units((FIXTURES / 'vaxchora_4_8.pdf').read_bytes(), 'EMEA/H/C/000001')[0]
    batches = RegimenBatches(CAPECITABINE, capped={extract.record_text(unit, 2)})

    stats = _stage_capecitabine(tmp_path, batches)

    counts = json.loads((tmp_path / 'side_effects' / stats['tag'] / 'summary' / 'metadata.json').read_text())['counts']
    contexts = _read(tmp_path, stats, 'contexts')
    # the fixture's two pages each give one footnote and one statement, the same on both
    assert counts['footnotes'] == 2
    assert counts['scope_statements'] == 2
    # vomiting's two marks on each page; '*' resolves on its page, the dagger nowhere
    assert counts['marks'] == 2 * contexts.filter(pl.col('adverseEvent') == 'vomiting').height
    assert counts['marks_resolved'] == counts['marks'] // 2
    for column, key in (('treatmentFrom', 'treatment_from'), ('sourceFrom', 'source_from')):
        assert counts[key] == {level: contexts.filter(pl.col(column) == level).height for level in LEVELS} | {
            'null': contexts[column].null_count()
        }
        assert sum(counts[key].values()) == contexts.height
    assert counts['treatment_from']['caption'] > 0
    assert counts['source_from']['section'] > 0
    assert counts['cut_cells_joined'] == int(contexts['cutCellJoined'].sum())
    assert counts['capped_unit_runs'] == 1
    assert counts['quartered'] == 0
    assert stats['capped_unit_runs'] == 1


def test_default_prompt_is_v8() -> None:
    assert extract.EXTRACT_PROMPT == 'extract_v8'
    assert SideEffectsEmaSettings(store_uri='gs://b/store', snapshot='s').extract_prompt == 'extract_v8'


IBRANCE_POOL = (
    'The overall safety profile of IBRANCE is based on pooled data from 872 patients who received palbociclib in '
    'combination with endocrine therapy (N=527 in combination with letrozole and N=345 in combination with '
    'fulvestrant) in randomised clinical studies in HR-positive, HER2-negative advanced or metastatic breast cancer.'
)
IBRANCE_FEBRILE = (
    'Febrile neutropenia has been reported in 0.9% of patients receiving IBRANCE in combination with fulvestrant'
)


def test_structured_contexts_pass_the_manifest_names_to_the_scopes():
    # Ibrance: the brand in capitals is the product, so the pool reaches the sentence only when the manifest's
    # medicineName reaches carry_scopes
    product = 'EMEA/H/C/003853'
    unit = Unit(
        f'{product}#0-6',
        product,
        f'{product}#0',
        6,
        b'',
        f'4.8 Undesirable effects Summary of the safety profile {IBRANCE_POOL} {IBRANCE_FEBRILE}.',
        False,
    )
    context = {'frequency_percent': 0.9, 'evidence_quote': IBRANCE_FEBRILE, 'source': 'clinical_trial'}
    event = {'adverse_event': 'Febrile neutropenia', 'term_canonical': None, 'assertion': 'observed'}
    statement = {
        'text': IBRANCE_POOL,
        'treatment': 'palbociclib in combination with endocrine therapy',
        'source': None,
        'applies_to': 'section',
    }
    output = json.dumps({
        'adverse_events': [event | {'contexts': [context]}],
        'footnotes': [],
        'scope_statements': [statement],
    })
    extractions = pl.DataFrame(
        [{'unit_key': unit.unit_key, 'run': run, 'output': output, 'error': None} for run in (1, 2, 3)],
        schema={'unit_key': pl.String, 'run': pl.Int64, 'output': pl.String, 'error': pl.String},
    )
    manifest = pl.DataFrame({
        'emaProductNumber': [product],
        'medicineName': ['Ibrance'],
        'inn': ['palbociclib'],
        'documentUrl': ['https://ema.example/ibrance.pdf'],
        'documentDate': ['2026-01-02'],
    })
    contexts, *_ = module.structured_contexts(extractions, units_frame([unit]), manifest, runs=3)

    assert contexts['sectionText'].to_list() == ['palbociclib in combination with endocrine therapy']
