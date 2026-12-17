import itertools
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import polars as pl
import pytest
from otter.config.model import Config

from pts.transformers.clinical_mira.side_effects import extract
from pts.transformers.clinical_mira.side_effects.judge import cap_judging, judge, judge_revision, select_for_judging
from pts.transformers.clinical_mira.side_effects.schemas import load_prompt
from pts.transformers.clinical_mira.side_effects.units import Unit


class FakeBatches:
    """Message Batches stand-in answering ``yes`` unless the event is ``nausea``, which gets ``no``."""

    def __init__(self, expire: bool = False) -> None:
        self.expire = expire
        self.created: list[list[dict]] = []

    def create(self, *, requests: list[dict]) -> SimpleNamespace:
        self.created.append(requests)
        return SimpleNamespace(id=f'batch_{len(self.created)}', processing_status='ended')

    def retrieve(self, batch_id: str) -> SimpleNamespace:
        return SimpleNamespace(id=batch_id, processing_status='ended', request_counts=SimpleNamespace(processing=0))

    def results(self, batch_id: str):
        for request in self.created[int(batch_id.split('_')[1]) - 1]:
            if self.expire:
                yield SimpleNamespace(custom_id=request['custom_id'], result=SimpleNamespace(type='expired'))
                continue
            question = request['params']['messages'][0]['content'][-1]['text']
            verdict = 'no' if "'nausea'" in question else 'yes'
            message = SimpleNamespace(
                stop_reason='end_turn',
                content=[SimpleNamespace(type='text', text=json.dumps({'verdict': verdict, 'reason': f'{verdict}.'}))],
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


@pytest.fixture(autouse=True)
def _distinct_run_ids(monkeypatch: pytest.MonkeyPatch) -> None:
    counter = itertools.count()
    monkeypatch.setattr(extract, 'new_run_id', lambda snapshot: f'{snapshot}-{next(counter)}')


def _summary(agreements: list[float]) -> pl.DataFrame:
    return pl.DataFrame({
        'emaProductNumber': ['EMEA/H/C/000001'] * len(agreements),
        'adverseEvent': [f'event {i}' for i in range(len(agreements))],
        'agreement': agreements,
        'unitKeys': [['smpc-1-4', 'smpc-1-5']] * len(agreements),
    })


def test_select_all_disagreements_and_seeded_sample() -> None:
    summary = _summary([1.0, 0.67, 1.0, 1.0, 0.33, 1.0, 1.0, 1.0, 0.67, 1.0])

    selected = select_for_judging(summary, sample_share=0.25)

    reasons = dict(zip(selected['adverseEvent'], selected['judgeReason'], strict=True))
    assert sorted(e for e, r in reasons.items() if r == 'disagreement') == ['event 1', 'event 4', 'event 8']
    assert sum(r == 'sample' for r in reasons.values()) == 2
    assert all(
        summary.filter(pl.col('adverseEvent') == e)['agreement'][0] == 1.0 for e, r in reasons.items() if r == 'sample'
    )
    assert select_for_judging(summary, sample_share=0.25).equals(selected)


def test_select_prose_only_rows() -> None:
    summary = _summary([1.0] * 8 + [0.5]).with_columns(
        pl.Series('tableContext', [False, False, False, False, True, True, True, False, False]),
        pl.Series(
            'frequencyCategory', [None, None, None, None, None, 'common', 'common', 'common', None], dtype=pl.String
        ),
    )

    selected = select_for_judging(summary, sample_share=0.0, seed=1, prose_share=0.5)

    reasons = dict(zip(selected['adverseEvent'], selected['judgeReason'], strict=True))
    assert reasons.pop('event 8') == 'disagreement'
    assert set(reasons.values()) == {'prose_only'}
    assert len(reasons) == 2
    assert set(reasons) <= {'event 0', 'event 1', 'event 2', 'event 3'}
    assert select_for_judging(summary, sample_share=0.0, seed=1, prose_share=0.5).equals(selected)

    everything = select_for_judging(summary, sample_share=1.0, seed=1, prose_share=1.0)
    reasons = dict(zip(everything['adverseEvent'], everything['judgeReason'], strict=True))
    assert [e for e, r in reasons.items() if r == 'prose_only'] == ['event 0', 'event 1', 'event 2', 'event 3']
    assert [e for e, r in reasons.items() if r == 'sample'] == ['event 4', 'event 5', 'event 6', 'event 7']


def _widened_summary() -> pl.DataFrame:
    """12 rows: 4 widened (one a disagreement), 2 prose-only, 4 other agreed, 2 other disagreements."""
    return _summary([1.0, 0.5, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 0.5, 0.5]).with_columns(
        pl.Series('quoteWidened', [True, True, True, True] + [False] * 8),
        pl.Series('tableContext', [False] * 12),
        pl.Series('frequencyCategory', [None] * 6 + ['common'] * 6, dtype=pl.String),
    )


def test_widened_rows_are_their_own_stratum() -> None:
    selected = select_for_judging(_widened_summary(), sample_share=1.0, prose_share=1.0, widened_share=1.0)

    reasons = dict(zip(selected['adverseEvent'], selected['judgeReason'], strict=True))
    assert sorted(e for e, r in reasons.items() if r == 'widened') == ['event 0', 'event 1', 'event 2', 'event 3']
    assert sorted(e for e, r in reasons.items() if r == 'prose_only') == ['event 4', 'event 5']
    assert sorted(e for e, r in reasons.items() if r == 'disagreement') == ['event 10', 'event 11']
    assert selected.height == 12
    assert selected['adverseEvent'].is_unique().all()


def test_widened_share_is_seeded() -> None:
    summary = _widened_summary()

    selected = select_for_judging(summary, sample_share=0.0, prose_share=0.0, widened_share=0.5, seed=3)

    widened = selected.filter(pl.col('judgeReason') == 'widened')['adverseEvent'].to_list()
    assert len(widened) == 2
    assert set(widened) <= {'event 0', 'event 1', 'event 2', 'event 3'}
    assert select_for_judging(summary, sample_share=0.0, prose_share=0.0, widened_share=0.5, seed=3).equals(selected)
    other = {
        tuple(
            select_for_judging(summary, sample_share=0.0, prose_share=0.0, widened_share=0.5, seed=s)
            .filter(pl.col('judgeReason') == 'widened')['adverseEvent']
            .to_list()
        )
        for s in range(8)
    }
    assert len(other) > 1, 'the seed picks among the widened rows'


def test_cap_judges_widened_first(tmp_path: Path) -> None:
    reasons = ['disagreement'] * 4 + ['sample'] * 4 + ['prose_only'] * 4 + ['widened'] * 3
    selected = _summary([0.5] * 15).with_columns(pl.Series('judgeReason', reasons))

    kept = _capped(tmp_path, selected, 3)

    assert kept['judgeReason'].to_list() == ['widened'] * 3
    assert _capped(tmp_path, selected, 3).equals(kept)


def test_summary_without_quote_widened_selects_as_before() -> None:
    summary = _summary([1.0, 0.67, 1.0, 1.0, 0.33, 1.0, 1.0, 1.0, 0.67, 1.0])

    selected = select_for_judging(summary, sample_share=0.25, widened_share=1.0)

    assert 'widened' not in selected['judgeReason'].to_list()
    assert selected.equals(select_for_judging(summary, sample_share=0.25))
    assert sorted(selected.filter(pl.col('judgeReason') == 'disagreement')['adverseEvent']) == [
        'event 1',
        'event 4',
        'event 8',
    ]
    assert selected.filter(pl.col('judgeReason') == 'sample').height == 2


def test_judge_prompt_says_no_for_manifestations() -> None:
    prompt = load_prompt('judge')

    for phrase in ('manifestation', 'grouping phrase', 'another product', 'placebo'):
        assert phrase in prompt


def _unit(smpc_id: str, page: int) -> Unit:
    return Unit(
        unit_key=f'{smpc_id}-{page}',
        ema_product_number='EMEA/H/C/000001',
        smpc_id=smpc_id,
        page=page,
        pdf=f'%PDF {smpc_id} {page}'.encode(),
        page_text='text',
        has_context=False,
    )


def test_judge_verdict_joined(tmp_path: Path) -> None:
    selected = _summary([0.67, 0.33]).with_columns(
        pl.Series('adverseEvent', ['rash', 'nausea']), pl.lit('disagreement').alias('judgeReason')
    )
    batches = FakeBatches()

    judged = judge(
        selected,
        [_unit('smpc-1', 4), _unit('smpc-1', 5), _unit('smpc-1', 9)],
        store_uri=str(tmp_path / 'store'),
        snapshot='v1',
        config=_config(tmp_path),
        client=_client(batches),
    )

    assert judged['adverseEvent'].to_list() == ['rash', 'nausea']
    assert judged['judgeVerdict'].to_list() == ['yes', 'no']
    assert judged['judgeRationale'].to_list() == ['yes.', 'no.']
    assert judged['judgeError'].to_list() == [None, None]
    content = batches.created[0][0]['params']['messages'][0]['content']
    assert [block['type'] for block in content] == ['document', 'document', 'text']
    assert content[-1]['text'].startswith("Does this page state '")

    judge(
        selected,
        [_unit('smpc-1', 4), _unit('smpc-1', 5)],
        store_uri=str(tmp_path / 'store'),
        snapshot='v1',
        config=_config(tmp_path),
        client=_client(batches),
    )
    assert len(batches.created) == 1


def test_judge_without_pages_has_null_verdict(tmp_path: Path) -> None:
    selected = _summary([0.5]).with_columns(pl.lit('disagreement').alias('judgeReason'))

    judged = judge(
        selected, [], store_uri=str(tmp_path / 'store'), snapshot='v1', config=_config(tmp_path), client=None
    )

    assert judged['judgeVerdict'].to_list() == [None]
    assert judged['judgeError'].to_list() == ['no_units']


def test_judge_revision_follows_prompt_and_model() -> None:
    assert len({judge_revision('m', 'p'), judge_revision('n', 'p'), judge_revision('m', 'q')}) == 3


def test_judge_sends_only_the_units_the_event_came_from(tmp_path: Path) -> None:
    selected = _summary([0.5]).with_columns(
        pl.Series('unitKeys', [['smpc-A-4', 'smpc-A-5']]), pl.lit('disagreement').alias('judgeReason')
    )
    units = [_unit('smpc-A', 4), _unit('smpc-A', 5), _unit('smpc-B', 7), _unit('smpc-A', 9)]
    batches = FakeBatches()

    judge(
        selected,
        units,
        store_uri=str(tmp_path / 'store'),
        snapshot='v1',
        config=_config(tmp_path),
        client=_client(batches),
    )

    content = batches.created[0][0]['params']['messages'][0]['content']
    assert [block['type'] for block in content] == ['document', 'document', 'text']


def test_judge_failed_request_has_the_error(tmp_path: Path) -> None:
    selected = _summary([0.5]).with_columns(pl.lit('disagreement').alias('judgeReason'))

    judged = judge(
        selected,
        [_unit('smpc-1', 4)],
        store_uri=str(tmp_path / 'store'),
        snapshot='v1',
        config=_config(tmp_path),
        client=_client(FakeBatches(expire=True)),
    )

    assert judged['judgeVerdict'].to_list() == [None]
    assert judged['judgeError'].to_list() == ['expired']


def _capped(
    tmp_path: Path, selected: pl.DataFrame, cap: int | None, seed: int = 0, reserve: float = 0.3
) -> pl.DataFrame:
    return cap_judging(
        selected,
        [_unit('smpc-1', 4), _unit('smpc-1', 5)],
        max_requests=cap,
        seed=seed,
        sample_reserve=reserve,
        store_uri=str(tmp_path / 'store'),
        config=_config(tmp_path),
    )


def _five(reasons: list[str]) -> pl.DataFrame:
    return _summary([0.5] * 5).with_columns(pl.Series('judgeReason', reasons))


def test_cap_judging_prefers_disagreements_and_is_seeded(tmp_path: Path) -> None:
    selected = _five(['sample', 'disagreement', 'sample', 'disagreement', 'sample'])

    kept = _capped(tmp_path, selected, 3, reserve=0.0)

    assert kept.height == 3
    assert kept['judgeReason'].to_list().count('disagreement') == 2
    assert kept['adverseEvent'].to_list() == sorted(kept['adverseEvent'].to_list()), 'original order kept'
    assert _capped(tmp_path, selected, 3, reserve=0.0).equals(kept)
    other = {tuple(_capped(tmp_path, selected, 1, seed=s)['adverseEvent'].to_list()) for s in range(8)}
    assert len(other) > 1, 'the seed picks among equals'


def test_cap_judging_reserves_sample_share(tmp_path: Path) -> None:
    reasons = ['disagreement'] * 30 + ['sample'] * 20 + ['prose_only'] * 20
    selected = _summary([0.5] * 70).with_columns(pl.Series('judgeReason', reasons))

    kept = _capped(tmp_path, selected, 10, reserve=0.3)

    assert kept['judgeReason'].value_counts().sort('judgeReason').rows() == [
        ('disagreement', 7),
        ('prose_only', 1),
        ('sample', 2),
    ]
    assert _capped(tmp_path, selected, 10, reserve=0.3).equals(kept)


def test_cap_judging_reserve_remainder_goes_to_the_other_group(tmp_path: Path) -> None:
    reasons = ['disagreement'] * 10 + ['sample'] * 1 + ['prose_only'] * 10
    selected = _summary([0.5] * 21).with_columns(pl.Series('judgeReason', reasons))

    kept = _capped(tmp_path, selected, 10, reserve=0.5)

    assert kept['judgeReason'].value_counts().sort('judgeReason').rows() == [
        ('disagreement', 5),
        ('prose_only', 4),
        ('sample', 1),
    ]


def test_cap_judging_keeps_everything_without_a_cap_or_under_it(tmp_path: Path) -> None:
    selected = _five(['sample'] * 5)

    assert _capped(tmp_path, selected, None).equals(selected)
    assert _capped(tmp_path, selected, 5).equals(selected)


def test_cap_judging_keeps_rows_already_judged(tmp_path: Path) -> None:
    selected = _five(['sample'] * 5)
    judge(
        selected.head(2),
        [_unit('smpc-1', 4), _unit('smpc-1', 5)],
        store_uri=str(tmp_path / 'store'),
        snapshot='v1',
        config=_config(tmp_path),
        client=_client(FakeBatches()),
    )

    kept = _capped(tmp_path, selected, 1)

    assert kept.height == 3
    assert {'event 0', 'event 1'} <= set(kept['adverseEvent'])
