import json

import polars as pl
import pytest

from pts.transformers.clinical_mira.side_effects.layers import grounded_frames, units_frame
from pts.transformers.clinical_mira.side_effects.structure import (
    FOOTNOTE_REACH,
    carry_table_numbers,
    column_bands,
    footnote_members,
    footnote_says,
    footnotes_frame,
    includes_clauses,
    marker_key,
    resolve_footnotes,
    table_key,
    table_key_expr,
)
from pts.transformers.clinical_mira.side_effects.units import Unit

FOOTNOTES = {
    'emaProductNumber': pl.String,
    'smpcId': pl.String,
    'page': pl.Int64,
    'tableKey': pl.String,
    'markerKey': pl.String,
    'text': pl.String,
    'agreement': pl.Float64,
}
CONTEXTS = {
    'emaProductNumber': pl.String,
    'smpcId': pl.String,
    'page': pl.Int64,
    'adverseEvent': pl.String,
    'tableNumber': pl.String,
    'rowMarks': pl.List(pl.String),
}

KALYDECO = 'EMEA/H/C/002494'
KALYDECO_P13 = (
    'Table 4: Adverse reactions\nSystem organ class Adverse reactions Frequency\n'
    'Infections and infestations Upper respiratory tract infection very common\nNasopharyngitis very common\n'
    'Influenza† common\nRhinitis common\nMetabolism and nutrition disorders\nHypoglycaemia† common\n'
)
KALYDECO_P14 = (
    'System organ class Adverse reactions Frequency\nGastrointestinal disorders Abdominal pain very common\n'
    'Nausea* common\n'
    '* Adverse reaction and frequency reported from clinical studies with ivacaftor in combination with '
    'tezacaftor/ivacaftor.\n'
    '† Adverse reaction and frequency reported from clinical studies with ivacaftor in combination with '
    'ivacaftor/tezacaftor/elexacaftor.\n'
)
KALYDECO_STAR = (
    'Adverse reaction and frequency reported from clinical studies with ivacaftor in combination with '
    'tezacaftor/ivacaftor.'
)
KALYDECO_DAGGER = (
    'Adverse reaction and frequency reported from clinical studies with ivacaftor in combination with '
    'ivacaftor/tezacaftor/elexacaftor.'
)
TECENTRIQ = 'EMEA/H/C/004143'
TECENTRIQ_AC = 'Includes reports of proteinuria, protein urine present'
ULTIBRO = 'EMEA/H/C/002679'
ULTIBRO_1 = 'Adverse reaction observed with Ultibro Breezhaler, but not with the individual components.'
ULTIBRO_2 = (
    'Reports received from post-marketing experience; frequencies calculated, however, on the basis of clinical '
    'trial data.'
)


def contexts(rows: list[dict]) -> pl.DataFrame:
    return pl.DataFrame(rows, schema=CONTEXTS)


def footnotes(rows: list[dict]) -> pl.DataFrame:
    return pl.DataFrame([{'agreement': 1.0} | r for r in rows], schema=FOOTNOTES)


def context(product: str, page: int, event: str, table: str | None, marks: list[str]) -> dict:
    return {
        'emaProductNumber': product,
        'smpcId': f'{product}#0',
        'page': page,
        'adverseEvent': event,
        'tableNumber': table,
        'rowMarks': marks,
    }


def footnote(product: str, page: int, table: str | None, marker: str, text: str) -> dict:
    return {
        'emaProductNumber': product,
        'smpcId': f'{product}#0',
        'page': page,
        'tableKey': table_key(table),
        'markerKey': marker,
        'text': text,
    }


def resolved(frame: pl.DataFrame) -> dict[str, tuple[list[tuple[str, str, int]], list[str]]]:
    return {
        r['adverseEvent']: ([(f['marker'], f['text'], f['page']) for f in r['rowFootnotes']], r['unresolvedMarks'])
        for r in frame.iter_rows(named=True)
    }


@pytest.mark.parametrize(
    ('table', 'key'),
    [
        ('Table 2', 'table2'),
        ('TABLE 2.', 'table2'),
        ('table 2', 'table2'),
        ('Table 3 (continued)', 'table3'),
        ('Table 2a', 'table2a'),
        # two tables named: the first is the context's
        ('Tables 4 and 5', 'table4'),
        ('Table A1', 'tablea1'),
        ('A1', None),
        ('Tabulated list of adverse reactions', None),
        ('Adverse reactions in ≥ 5% of patients', None),
        ('5', 'table5'),
        (' 18 ', 'table18'),
        ('', None),
        (None, None),
    ],
)
def test_table_key_forms(table, key):
    assert table_key(table) == key


def test_table_key_expr_agrees_with_table_key():
    texts = [
        'Table 2',
        'TABLE 2.',
        'Table 3 (continued)',
        'Tables 4 and 5',
        'Table A1',
        'A1',
        '5',
        'Adverse reactions in ≥ 5% of patients',
        'in 5% of',
        None,
    ]
    keys = pl.select(table_key_expr(pl.Series(texts, dtype=pl.String))).to_series().to_list()
    assert keys == [table_key(t) for t in texts]


def test_marker_key_superscripts():
    assert marker_key('¹') == '1'
    assert marker_key(' ² ') == '2'
    assert marker_key('a') == 'a'
    assert marker_key('A') == 'A'
    assert marker_key('†') == '†'


def test_footnote_on_same_page_resolves():
    frame = resolve_footnotes(
        contexts([context(KALYDECO, 14, 'Nausea', 'Table 4', ['*'])]),
        footnotes([
            footnote(KALYDECO, 14, 'Table 4', '*', KALYDECO_STAR),
            footnote(KALYDECO, 14, 'Table 4', '†', KALYDECO_DAGGER),
        ]),
    )
    assert resolved(frame) == {'Nausea': ([('*', KALYDECO_STAR, 14)], [])}


def test_tecentriq_footnote_on_next_page_resolves():
    frame = resolve_footnotes(
        contexts([context(TECENTRIQ, 22, 'Proteinuria', 'Table 3', ['ac'])]),
        footnotes([footnote(TECENTRIQ, 23, 'Table 3', 'ac', TECENTRIQ_AC)]),
    )
    assert resolved(frame) == {'Proteinuria': ([('ac', TECENTRIQ_AC, 23)], [])}


def test_ultibro_footnote_on_later_page_resolves():
    frame = resolve_footnotes(
        contexts([
            context(ULTIBRO, 7, 'Angioedema', 'Table 1', ['2']),
            context(ULTIBRO, 8, 'Dysphonia', 'Table 1', ['2']),
        ]),
        footnotes([
            footnote(ULTIBRO, 8, 'Table 1', '1', ULTIBRO_1),
            footnote(ULTIBRO, 8, 'Table 1', '2', ULTIBRO_2),
        ]),
    )
    assert resolved(frame) == {
        'Angioedema': ([('2', ULTIBRO_2, 8)], []),
        'Dysphonia': ([('2', ULTIBRO_2, 8)], []),
    }


def test_footnote_beyond_reach_stays_unresolved():
    rows = footnotes([footnote(TECENTRIQ, 22 + FOOTNOTE_REACH + 1, 'Table 3', 'ac', TECENTRIQ_AC)])
    frame = resolve_footnotes(contexts([context(TECENTRIQ, 22, 'Proteinuria', 'Table 3', ['ac'])]), rows)
    assert resolved(frame) == {'Proteinuria': ([], ['ac'])}


def test_later_page_wins_over_earlier_page():
    frame = resolve_footnotes(
        contexts([context(ULTIBRO, 7, 'Angioedema', 'Table 1', ['2'])]),
        footnotes([
            footnote(ULTIBRO, 6, 'Table 1', '2', 'Earlier'),
            footnote(ULTIBRO, 9, 'Table 1', '2', ULTIBRO_2),
        ]),
    )
    assert resolved(frame) == {'Angioedema': ([('2', ULTIBRO_2, 9)], [])}


def test_cross_page_join_takes_a_null_table_number_on_either_side():
    # Task 12c reverses this test's earlier rule (both keys equal and not null off the row's page): v8 leaves the key
    # null on continuation pages and on footnotes printed after the table
    rows = footnotes([footnote(TECENTRIQ, 23, 'Table 3', 'ac', TECENTRIQ_AC)])
    frame = resolve_footnotes(contexts([context(TECENTRIQ, 22, 'Proteinuria', None, ['ac'])]), rows)
    assert resolved(frame) == {'Proteinuria': ([('ac', TECENTRIQ_AC, 23)], [])}
    rows = footnotes([footnote(TECENTRIQ, 23, None, 'ac', TECENTRIQ_AC)])
    frame = resolve_footnotes(contexts([context(TECENTRIQ, 22, 'Proteinuria', 'Table 3', ['ac'])]), rows)
    assert resolved(frame) == {'Proteinuria': ([('ac', TECENTRIQ_AC, 23)], [])}


def test_cross_page_join_never_takes_another_table_s_footnote():
    rows = footnotes([footnote(TECENTRIQ, 23, 'Table 4', 'ac', TECENTRIQ_AC)])
    frame = resolve_footnotes(contexts([context(TECENTRIQ, 22, 'Proteinuria', 'Table 3', ['ac'])]), rows)
    assert resolved(frame) == {'Proteinuria': ([], ['ac'])}


def test_an_equal_table_further_away_wins_over_a_nearer_null_one():
    # Task 12c fix round 1 reverses this test's earlier order (nearest page first): off the row's page, a null key
    # may be another table's footnote, as single-letter markers repeat between tables
    frame = resolve_footnotes(
        contexts([context(TECENTRIQ, 22, 'Proteinuria', 'Table 3', ['ac'])]),
        footnotes([
            footnote(TECENTRIQ, 24, 'Table 3', 'ac', TECENTRIQ_AC),
            footnote(TECENTRIQ, 23, None, 'ac', 'Nearer'),
            footnote(TECENTRIQ, 21, None, 'ac', 'Before'),
        ]),
    )
    assert resolved(frame) == {'Proteinuria': ([('ac', TECENTRIQ_AC, 24)], [])}


def test_an_equal_table_before_wins_over_a_null_one_after():
    frame = resolve_footnotes(
        contexts([context(TECENTRIQ, 22, 'Proteinuria', 'Table 3', ['ac'])]),
        footnotes([
            footnote(TECENTRIQ, 23, None, 'ac', 'After'),
            footnote(TECENTRIQ, 21, 'Table 3', 'ac', TECENTRIQ_AC),
        ]),
    )
    assert resolved(frame) == {'Proteinuria': ([('ac', TECENTRIQ_AC, 21)], [])}


def test_the_row_s_page_wins_over_an_equal_table_off_it():
    frame = resolve_footnotes(
        contexts([context(TECENTRIQ, 22, 'Proteinuria', 'Table 3', ['ac'])]),
        footnotes([
            footnote(TECENTRIQ, 23, 'Table 3', 'ac', 'Next'),
            footnote(TECENTRIQ, 22, None, 'ac', TECENTRIQ_AC),
        ]),
    )
    assert resolved(frame) == {'Proteinuria': ([('ac', TECENTRIQ_AC, 22)], [])}


def test_equal_table_wins_over_a_null_one_on_the_same_later_page():
    frame = resolve_footnotes(
        contexts([context(TECENTRIQ, 22, 'Proteinuria', 'Table 3', ['ac'])]),
        footnotes([
            footnote(TECENTRIQ, 23, None, 'ac', 'Other'),
            footnote(TECENTRIQ, 23, 'Table 3', 'ac', TECENTRIQ_AC),
        ]),
    )
    assert resolved(frame) == {'Proteinuria': ([('ac', TECENTRIQ_AC, 23)], [])}


def test_forward_page_wins_over_a_backward_one_with_null_keys():
    frame = resolve_footnotes(
        contexts([context(TECENTRIQ, 22, 'Proteinuria', None, ['ac'])]),
        footnotes([
            footnote(TECENTRIQ, 21, None, 'ac', 'Before'),
            footnote(TECENTRIQ, 23, None, 'ac', TECENTRIQ_AC),
        ]),
    )
    assert resolved(frame) == {'Proteinuria': ([('ac', TECENTRIQ_AC, 23)], [])}


def test_same_page_join_takes_a_null_table_number_on_either_side():
    frame = resolve_footnotes(
        contexts([
            context(KALYDECO, 14, 'Nausea', None, ['*']),
            context(KALYDECO, 14, 'Abdominal pain upper', 'Table 4', ['†']),
        ]),
        footnotes([
            footnote(KALYDECO, 14, 'Table 4', '*', KALYDECO_STAR),
            footnote(KALYDECO, 14, None, '†', KALYDECO_DAGGER),
        ]),
    )
    assert resolved(frame) == {
        'Nausea': ([('*', KALYDECO_STAR, 14)], []),
        'Abdominal pain upper': ([('†', KALYDECO_DAGGER, 14)], []),
    }


def test_two_tables_on_a_page_keep_their_footnotes():
    # two tables on one page, each marking a row with an asterisk (Kalydeco's wordings): each keeps its own footnote
    frame = resolve_footnotes(
        contexts([
            context(KALYDECO, 14, 'Nausea', 'Table 4', ['*']),
            context(KALYDECO, 14, 'Rash', 'Table 5', ['*']),
        ]),
        footnotes([
            footnote(KALYDECO, 14, 'Table 4', '*', KALYDECO_STAR),
            footnote(KALYDECO, 14, 'Table 5', '*', KALYDECO_DAGGER),
        ]),
    )
    assert resolved(frame) == {
        'Nausea': ([('*', KALYDECO_STAR, 14)], []),
        'Rash': ([('*', KALYDECO_DAGGER, 14)], []),
    }


def test_exact_table_wins_over_a_null_one_on_the_same_page():
    # a merge of two halves keeps the footnote twice when the halves disagree on its table number
    frame = resolve_footnotes(
        contexts([context(KALYDECO, 14, 'Nausea', 'Table 4', ['*'])]),
        footnotes([
            footnote(KALYDECO, 14, None, '*', 'Adverse reaction and frequency reported from clinical studies'),
            footnote(KALYDECO, 14, 'Table 4', '*', KALYDECO_STAR),
        ]),
    )
    assert resolved(frame) == {'Nausea': ([('*', KALYDECO_STAR, 14)], [])}


def test_contexts_without_marks_get_empty_lists():
    frame = resolve_footnotes(
        contexts([context(KALYDECO, 13, 'Rhinitis', 'Table 4', []), context(KALYDECO, 13, 'Headache', None, [])]),
        footnotes([footnote(KALYDECO, 14, 'Table 4', '†', KALYDECO_DAGGER)]),
    )
    assert resolved(frame) == {'Rhinitis': ([], []), 'Headache': ([], [])}
    assert frame.columns == [*CONTEXTS, 'rowFootnotes', 'unresolvedMarks']
    assert frame.schema['rowFootnotes'] == pl.List(
        pl.Struct({'marker': pl.String, 'text': pl.String, 'page': pl.Int64})
    )
    assert frame.schema['unresolvedMarks'] == pl.List(pl.String)


def test_resolve_footnotes_on_empty_frames():
    frame = resolve_footnotes(contexts([]), footnotes([]))
    assert frame.height == 0
    assert frame.columns == [*CONTEXTS, 'rowFootnotes', 'unresolvedMarks']


# the stored extractions, end to end


def _unit(page: int, text: str) -> Unit:
    return Unit(f'kalydeco-{page}', KALYDECO, f'{KALYDECO}#0', page, b'', text, False)


def _event(name: str, quote: str, marks: list[str]) -> dict:
    context = {
        'frequency_word': 'common',
        'evidence_quote': quote,
        'source': 'clinical_trial',
        'table_number': 'Table 4',
        'table_caption': 'Table 4: Adverse reactions',
        'column_header': 'Frequency',
        'row_marks': marks,
        'term_as_written': name,
    }
    return {'adverse_event': name, 'term_canonical': None, 'assertion': 'observed', 'contexts': [context]}


def _output(events: list[dict], notes: list[dict]) -> str:
    return json.dumps({'adverse_events': events, 'footnotes': notes, 'scope_statements': []})


def _extractions(rows: list[tuple[str, int, str]]) -> pl.DataFrame:
    return pl.DataFrame(
        [{'unit_key': k, 'run': r, 'output': o, 'error': None} for k, r, o in rows],
        schema={'unit_key': pl.String, 'run': pl.Int64, 'output': pl.String, 'error': pl.String},
    )


MANIFEST = pl.DataFrame({
    'emaProductNumber': [KALYDECO],
    'documentUrl': ['https://ema.example/kalydeco.pdf'],
    'documentDate': ['2026-01-02'],
})


def test_kalydeco_dagger_footnote_on_next_page_resolves():
    p13 = _output(
        [_event('Influenza', 'Influenza† common', ['†']), _event('Hypoglycaemia', 'Hypoglycaemia† common', ['†'])],
        [],
    )
    p14 = _output(
        [_event('Nausea', 'Nausea* common', ['*'])],
        [
            {'marker': '*', 'text': KALYDECO_STAR, 'table_number': 'Table 4'},
            {'marker': '†', 'text': KALYDECO_DAGGER, 'table_number': 'Table 4'},
        ],
    )
    extractions = _extractions([(f'kalydeco-{p}', r, o) for r in (1, 2, 3) for p, o in ((13, p13), (14, p14))])
    units = units_frame([_unit(13, KALYDECO_P13), _unit(14, KALYDECO_P14)])
    found, dropped, notes = grounded_frames(extractions, units, MANIFEST)

    assert dropped.height == 0
    assert notes.select('page', 'tableKey', 'markerKey', 'agreement').rows() == [
        (14, 'table4', '*', 1.0),
        (14, 'table4', '†', 1.0),
    ]
    assert resolved(resolve_footnotes(found, notes)) == {
        'Influenza': ([('†', KALYDECO_DAGGER, 14)], []),
        'Hypoglycaemia': ([('†', KALYDECO_DAGGER, 14)], []),
        'Nausea': ([('*', KALYDECO_STAR, 14)], []),
    }


def test_repeated_row_marks_give_one_footnote():
    p14 = _output(
        [_event('Nausea', 'Nausea* common', ['*', '*'])],
        [{'marker': '*', 'text': KALYDECO_STAR, 'table_number': 'Table 4'}],
    )
    extractions = _extractions([('kalydeco-14', r, p14) for r in (1, 2, 3)])
    found, _, notes = grounded_frames(extractions, units_frame([_unit(14, KALYDECO_P14)]), MANIFEST)

    assert found['rowMarks'].to_list() == [['*']]
    assert resolved(resolve_footnotes(found, notes)) == {'Nausea': ([('*', KALYDECO_STAR, 14)], [])}


def test_footnotes_frame_mode_and_agreement_over_runs():
    star = {'marker': '*', 'text': KALYDECO_STAR, 'table_number': 'Table 4'}
    spaced = star | {'text': f'  {KALYDECO_STAR.replace(" with ", "  with ")} '}
    superscript = {'marker': '¹', 'text': ULTIBRO_1, 'table_number': 'TABLE 4.'}
    extractions = _extractions([
        ('kalydeco-14', 1, _output([], [star, superscript])),
        ('kalydeco-14', 2, _output([], [spaced])),
        ('kalydeco-14', 3, None),
    ])
    notes = footnotes_frame(extractions, units_frame([_unit(14, KALYDECO_P14)]), runs=3)

    assert notes.columns == list(FOOTNOTES)
    assert notes.rows() == [
        (KALYDECO, f'{KALYDECO}#0', 14, 'table4', '*', KALYDECO_STAR, pytest.approx(2 / 3)),
        (KALYDECO, f'{KALYDECO}#0', 14, 'table4', '1', ULTIBRO_1, pytest.approx(1 / 3)),
    ]


def test_footnotes_frame_of_v7_records_is_empty():
    v7 = json.dumps({'adverse_events': []})
    notes = footnotes_frame(_extractions([('kalydeco-14', 1, v7)]), units_frame([_unit(14, KALYDECO_P14)]), runs=3)
    assert notes.height == 0 and notes.schema == pl.Schema(FOOTNOTES)


# the footnotes of the labels' tables
ULTIBRO_2_BROKEN = ULTIBRO_2.replace('of clinical', 'of \nclinical')
ULTIBRO_SUBSTANCES = ['indacaterol', 'glycopyrronium']
ORKAMBI_STAR = 'Adverse reactions and frequencies observed in patients in clinical studies with ivacaftor monotherapy.'
KAFTRIO_DAGGER = (
    'Liver injury (ALT and AST and total bilirubin increase) reported from post-marketing data with \n'
    'IVA/TEZ/ELX in combination with IVA. Frequency cannot be estimated from the available data.'
)


@pytest.mark.parametrize(
    ('text', 'substances', 'regimen', 'says'),
    [
        (ULTIBRO_1, ULTIBRO_SUBSTANCES, None, 'not_components'),
        # as the PDF text breaks it over lines
        (ULTIBRO_2_BROKEN, ULTIBRO_SUBSTANCES, None, 'postmarketing'),
        # post-marketing before the combination it names
        (KAFTRIO_DAGGER, ['ivacaftor', 'tezacaftor', 'elexacaftor'], None, 'postmarketing'),
        (ORKAMBI_STAR, ['lumacaftor', 'ivacaftor'], None, 'component_alone'),
        # the rules leave Kalydeco's dagger undecided; the typing pass types it a combination
        (KALYDECO_DAGGER, ['ivacaftor'], None, None),
        (KALYDECO_DAGGER, ['ivacaftor'], ('combination', ['elexacaftor', 'tezacaftor']), 'combination_only'),
        ('Fatal cases have been reported.', ['ivacaftor'], None, None),
        (None, ['ivacaftor'], None, None),
    ],
)
def test_footnote_says(text, substances, regimen, says):
    assert footnote_says(text, substances, regimen) == says


# the table number carried onto a continuation page

REVLIMID = 'EMEA/H/C/000717'
REVLIMID_P29 = (
    'Table 2: ADRs reported in clinical studies in patients with MM treated with lenalidomide in combination with '
    'bortezomib and dexamethasone Infections and infestations Pneumonia◊,◊◊ Urinary tract infection'
)
REVLIMID_P30 = 'Nervous system disorders Peripheral sensory neuropathy Dizziness Tremor Eye disorders Cataract'
REVLIMID_P31 = 'Skin and subcutaneous tissue disorders Rash Pruritus Table 3: Pooled MM monotherapy Neutropenia Anaemia'


def _placed(page: int, event: str, quote: str, table: str | None, location: str | None = 'SOC row') -> dict:
    return {
        'emaProductNumber': REVLIMID,
        'smpcId': f'{REVLIMID}#0',
        'page': page,
        'adverseEvent': event,
        'evidenceQuote': quote,
        'tableNumber': table,
        'tableLocation': location,
    }


def _revlimid_units(pages: dict[int, str]) -> pl.DataFrame:
    return units_frame([Unit(f'r-{p}', REVLIMID, f'{REVLIMID}#0', p, b'', t, False) for p, t in pages.items()])


def test_continuation_pages_take_the_table_continued_from_the_page_before():
    # Revlimid p29-31: Table 2's continuation pages print no table number
    rows = [
        _placed(29, 'Pneumonia', 'Pneumonia', 'Table 2'),
        _placed(30, 'Dizziness', 'Dizziness', None),
        _placed(30, 'Cataract', 'Cataract', None),
        _placed(31, 'Rash', 'Rash', None),
        _placed(31, 'Neutropenia', 'Neutropenia', None),
        _placed(31, 'Anaemia', 'Anaemia', 'Table 3'),
    ]
    units = _revlimid_units({29: REVLIMID_P29, 30: REVLIMID_P30, 31: REVLIMID_P31})
    carried = carry_table_numbers(pl.DataFrame(rows), units)
    assert carried['tableNumber'].to_list() == ['Table 2', 'Table 2', 'Table 2', 'Table 2', None, 'Table 3']


def test_only_table_contexts_take_a_carried_number():
    rows = [
        _placed(29, 'Pneumonia', 'Pneumonia', 'Table 2'),
        _placed(30, 'Dizziness', 'Dizziness', None, location=None),
    ]
    units = _revlimid_units({29: REVLIMID_P29, 30: REVLIMID_P30})
    assert carry_table_numbers(pl.DataFrame(rows), units)['tableNumber'].to_list() == ['Table 2', None]


def test_the_last_numbered_table_of_the_page_before_is_carried():
    p29 = REVLIMID_P29.replace('Table 2:', 'Table 1: maintenance Sepsis Table 2:')
    rows = [
        _placed(29, 'Sepsis', 'Sepsis', 'Table 1'),
        _placed(29, 'Pneumonia', 'Pneumonia', 'Table 2'),
        _placed(30, 'Dizziness', 'Dizziness', None),
    ]
    units = _revlimid_units({29: p29, 30: REVLIMID_P30})
    assert carry_table_numbers(pl.DataFrame(rows), units)['tableNumber'].to_list() == ['Table 1', 'Table 2', 'Table 2']


REVLIMID_P29_TWO_TABLES = (
    'Musculoskeletal and connective tissue disorders Very common Muscle spasms Common Myalgia, Musculoskeletal pain '
    '◊ Adverse reactions reported as serious in clinical trials in patients with NDMM who had undergone ASCT '
    'a "Pneumonia" combined AE term includes the following PTs: Bronchopneumonia, Lobar pneumonia '
    'Tabulated summary for combination therapy in MM '
    'Table 2. ADRs reported in clinical studies in patients with multiple myeloma treated with lenalidomide in '
    'combination with bortezomib and dexamethasone, dexamethasone, or melphalan and prednisone '
    'Infections and infestations Very common Pneumonia◊, ◊◊, Upper respiratory tract infection◊'
)
REVLIMID_P30_CARDIAC = (
    'Cardiac disorders Common Atrial fibrillation◊, ◊◊, Bradycardia Uncommon Congestive cardiac failure◊, '
    'Arrhythmia, QT prolongation, Atrial flutter, Ventricular extrasystoles'
)


def test_a_caption_less_page_continues_the_table_opened_last():
    # Revlimid: Table 1 ends on p29 with its footnotes, and p29 opens Table 2; p30 continues Table 2. The footnote
    # member's quote is not found on the page, so it no longer counts as Table 1's last row at the page's end.
    rows = [
        _placed(29, 'Muscle spasms', 'Muscle spasms', 'Table 1'),
        _placed(29, 'Bronchopneumonia', '"Pneumonia" combined AE term includes ... Bronchopneumonia', 'Table 1'),
        _placed(29, 'Pneumonia', 'Pneumonia◊, ◊◊', 'Table 2'),
        _placed(30, 'Arrhythmia', 'Arrhythmia, QT prolongation', None),
        _placed(30, 'Atrial flutter', 'Atrial flutter', None),
    ]
    units = _revlimid_units({29: REVLIMID_P29_TWO_TABLES, 30: REVLIMID_P30_CARDIAC})
    carried = carry_table_numbers(pl.DataFrame(rows), units)
    assert carried['tableNumber'].to_list() == ['Table 1', 'Table 1', 'Table 2', 'Table 2', 'Table 2']


def test_a_second_unnumbered_table_on_the_continuation_page_takes_no_number():
    # Revlimid p30 continues Table 2; a table printed below it with no number of its own (Tadalafil Lilly's post-
    # marketing table wording) is another table
    second = (
        'Tabulated list of adverse reactions The table below lists the adverse reactions observed from spontaneous '
        'reporting System Organ Class Very common Common Uncommon Rare Headache Back pain'
    )
    rows = [
        _placed(29, 'Pneumonia', 'Pneumonia', 'Table 2'),
        _placed(30, 'Dizziness', 'Dizziness', None),
        _placed(30, 'Headache', 'Headache', None),
        _placed(30, 'Back pain', 'Back pain (not on the page)', None),
    ]
    units = _revlimid_units({29: REVLIMID_P29, 30: f'{REVLIMID_P30} {second}'})
    assert carry_table_numbers(pl.DataFrame(rows), units)['tableNumber'].to_list() == ['Table 2', 'Table 2', None, None]


def test_a_band_header_repeated_over_the_continuation_starts_no_table():
    # 006302 p20 repeats Table 7's header (its minus sign as a hyphen), and its first row prints bands in a row: no
    # second table starts
    p20 = (
        'Combination of Pomalidomide/ Pomalidomide/ treatment bortezomib/dexamethasone dexamethasone System Organ '
        'Class All ADRs Grade 3-4 All ADRs Grade 3-4 /Preferred term ADRs ADRs Pyrexia Very common Common Very '
        'common Common Oedema peripheral Very common Common Very common Common'
    )
    rows = [
        _placed(29, 'Pneumonia', 'Pneumonia', 'Table 2'),
        _placed(30, 'Pyrexia', 'Pyrexia Very common Common', None),
        _placed(30, 'Oedema peripheral', 'Oedema peripheral Common (cell split)', None),
    ]
    units = _revlimid_units({29: REVLIMID_P29, 30: p20})
    assert carry_table_numbers(pl.DataFrame(rows), units)['tableNumber'].to_list() == ['Table 2', 'Table 2', 'Table 2']


def test_no_number_is_carried_over_a_gap_or_into_another_smpc():
    rows = [
        _placed(29, 'Pneumonia', 'Pneumonia', 'Table 2'),
        _placed(31, 'Rash', 'Rash', None),
        _placed(30, 'Dizziness', 'Dizziness', None) | {'smpcId': f'{REVLIMID}#1'},
    ]
    units = _revlimid_units({29: REVLIMID_P29, 31: REVLIMID_P31})
    assert carry_table_numbers(pl.DataFrame(rows), units)['tableNumber'].to_list() == ['Table 2', None, None]


# footnote members: "X includes a, b, c" footnotes expanded into manifestations

TECVAYLI = 'EMEA/H/C/005865'
TECVAYLI_SEPSIS = 'Sepsis includes bacteraemia, sepsis, and septic shock'
TECVAYLI_P18 = 'Infections and infestations Sepsise Very common Pneumoniab COVID-19'
TECVAYLI_P19 = (
    'Blood and lymphatic system disorders Neutropeniaf a Viral infection includes COVID-19 e Sepsis includes '
    'bacteraemia, sepsis, and septic shock f Neutropenia includes neutropenia and neutrophil count decreased'
)
MEMBER_COLUMNS = {
    'emaProductNumber': pl.String,
    'smpcId': pl.String,
    'page': pl.Int64,
    'adverseEvent': pl.String,
    'termCanonical': pl.String,
    'eventRole': pl.String,
    'parentEvent': pl.String,
    'frequencyWord': pl.String,
    'frequencyPercent': pl.Float64,
    'treatmentDescription': pl.String,
    'tableLocation': pl.String,
    'tableNumber': pl.String,
    'evidenceQuote': pl.String,
    'agreement': pl.Float64,
    'unitKeys': pl.List(pl.String),
    'rowMarks': pl.List(pl.String),
    'rowFootnotes': pl.List(pl.Struct({'marker': pl.String, 'text': pl.String, 'page': pl.Int64})),
}


def _member_context(page: int, event: str, *, notes: list[dict] | None = None, **kw) -> dict:
    return {
        'emaProductNumber': TECVAYLI,
        'smpcId': f'{TECVAYLI}#0',
        'page': page,
        'adverseEvent': event,
        'termCanonical': None,
        'eventRole': 'reaction',
        'parentEvent': None,
        'frequencyWord': 'very common',
        'frequencyPercent': None,
        'treatmentDescription': 'teclistamab',
        'tableLocation': 'Infections and infestations, Very common',
        'tableNumber': 'Table 4',
        'evidenceQuote': event,
        'agreement': 0.67,
        'unitKeys': [f't-{page}'],
        'rowMarks': [n['marker'] for n in notes or []],
        'rowFootnotes': notes or [],
    } | kw


def _tecvayli_units() -> pl.DataFrame:
    return units_frame([
        Unit('t-18', TECVAYLI, f'{TECVAYLI}#0', 18, b'', TECVAYLI_P18, False),
        Unit('t-19', TECVAYLI, f'{TECVAYLI}#0', 19, b'', TECVAYLI_P19, False),
    ])


def _tecvayli_note(page: int, marker: str, text: str, table: str | None = None) -> dict:
    return footnote(TECVAYLI, page, table, marker, text) | {'agreement': 1.0}


def _members(frame: pl.DataFrame) -> list[tuple]:
    return (
        frame
        .filter(pl.col('eventRole') == 'manifestation')
        .select(
            'page',
            'adverseEvent',
            'parentEvent',
            'frequencyWord',
            'treatmentDescription',
            'tableNumber',
            'evidenceQuote',
        )
        .rows()
    )


def test_includes_footnote_of_a_marked_row_gives_manifestations():
    # Tecvayli p18-19: "Sepsis includes ..." is listed as a footnote and its terms left out
    note = {'marker': 'e', 'text': TECVAYLI_SEPSIS, 'page': 19}
    contexts = pl.DataFrame([_member_context(18, 'Sepsis', notes=[note])], schema=MEMBER_COLUMNS)
    notes = footnotes([_tecvayli_note(19, 'e', TECVAYLI_SEPSIS)])
    expanded = footnote_members(contexts, notes, _tecvayli_units())
    member = ('teclistamab', 'Table 4', TECVAYLI_SEPSIS)
    assert _members(expanded) == [
        (19, 'bacteraemia', 'Sepsis', None, *member),
        (19, 'septic shock', 'Sepsis', None, *member),
    ]
    added = expanded.filter(pl.col('eventRole') == 'manifestation').row(0, named=True)
    assert (added['agreement'], added['unitKeys'], added['rowMarks'], added['rowFootnotes']) == (0.67, ['t-19'], [], [])


def test_includes_footnote_finds_its_parent_by_name():
    contexts = pl.DataFrame([_member_context(19, 'Neutropenia')], schema=MEMBER_COLUMNS)
    text = 'Neutropenia includes neutropenia and neutrophil count decreased'
    expanded = footnote_members(contexts, footnotes([_tecvayli_note(19, 'f', text)]), _tecvayli_units())
    assert [r[1:3] for r in _members(expanded)] == [('neutrophil count decreased', 'Neutropenia')]


def test_each_clause_of_an_includes_footnote_goes_to_its_own_parent():
    # Invega footnote e: "Insomnia includes: initial insomnia, middle insomnia; Convulsion includes: ..."
    text = 'Insomnia includes: initial insomnia, middle insomnia; Convulsion includes: grand mal convulsion.'
    units = units_frame([
        Unit('t-11', TECVAYLI, f'{TECVAYLI}#0', 11, b'', f'Psychiatric disorders insomniae e {text}', False)
    ])
    contexts = pl.DataFrame([_member_context(11, 'insomnia'), _member_context(11, 'convulsion')], schema=MEMBER_COLUMNS)
    expanded = footnote_members(contexts, footnotes([_tecvayli_note(11, 'e', text)]), units)
    assert [r[1:3] for r in _members(expanded)] == [
        ('initial insomnia', 'insomnia'),
        ('middle insomnia', 'insomnia'),
        ('grand mal convulsion', 'convulsion'),
    ]


def test_combined_term_footnote_names_its_parent():
    # Revlimid p29 footnote a
    text = "'Pneumonia' combined AE term includes the following PTs: Bronchopneumonia, Lobar pneumonia"
    units = units_frame([Unit('t-29', TECVAYLI, f'{TECVAYLI}#0', 29, b'', f'Pneumoniaa a {text}', False)])
    contexts = pl.DataFrame([_member_context(29, 'Pneumonia')], schema=MEMBER_COLUMNS)
    expanded = footnote_members(contexts, footnotes([_tecvayli_note(29, 'a', text)]), units)
    assert [r[1:3] for r in _members(expanded)] == [('Bronchopneumonia', 'Pneumonia'), ('Lobar pneumonia', 'Pneumonia')]


def test_footnote_members_already_extracted_or_not_printed_are_not_added():
    note = {'marker': 'e', 'text': TECVAYLI_SEPSIS, 'page': 19}
    contexts = pl.DataFrame(
        [
            _member_context(18, 'Sepsis', notes=[note]),
            _member_context(19, 'Septic shock', eventRole='manifestation', parentEvent='Sepsis', frequencyWord=None),
        ],
        schema=MEMBER_COLUMNS,
    )
    notes = footnotes([_tecvayli_note(19, 'e', TECVAYLI_SEPSIS)])
    assert [r[1] for r in _members(footnote_members(contexts, notes, _tecvayli_units()))] == [
        'Septic shock',
        'bacteraemia',
    ]
    # a footnote whose text is not on its page adds nothing
    paraphrase = footnotes([_tecvayli_note(19, 'e', 'Sepsis includes bacteraemia and urosepsis')])
    contexts = pl.DataFrame([_member_context(18, 'Sepsis')], schema=MEMBER_COLUMNS)
    assert footnote_members(contexts, paraphrase, _tecvayli_units()).height == 1


def test_includes_footnote_without_a_parent_adds_nothing():
    contexts = pl.DataFrame([_member_context(18, 'Pneumonia')], schema=MEMBER_COLUMNS)
    notes = footnotes([_tecvayli_note(19, 'e', TECVAYLI_SEPSIS)])
    assert footnote_members(contexts, notes, _tecvayli_units()).equals(contexts)


# a "column N" cell without a band takes the band header's N-th column

INVEGA = 'EMEA/H/C/000746'
INVEGA_P9_ALT = (
    'very common (≥ 1/10), common (≥ 1/100 to < 1/10), uncommon (≥ 1/1 000 to < 1/100), rare (≥ 1/10 000 to '
    '< 1/1 000), very rare (< 1/10 000), and not \nknown (cannot be estimated from the available data). Within each '
    'frequency grouping, adverse \nreactions are presented in order of decreasing seriousness.\nSystem Organ \nClass\n'
    'Adverse Drug Reaction\nFrequency\nVery \ncommon\nCommon Uncommon Rare Not known\nInfections and \ninfestations\n'
    'bronchitis, upper \nrespiratory tract \ninfection'
)
INVEGA_P11_ALT = 'Hepatobiliary \ndisorders\ntransaminases \nincreased\ngamma-glutamyltran\nsferase increased'


def _invega_units(pages: dict[int, str]) -> pl.DataFrame:
    return units_frame([
        Unit(f'i-{p}', INVEGA, f'{INVEGA}#0', p, b'', ' '.join(t.split()), False, page_text_alt=t)
        for p, t in pages.items()
    ])


def _cell(page: int, event: str, location: str | None, band: str | None = None, percent: float | None = None) -> dict:
    return {
        'smpcId': f'{INVEGA}#0',
        'page': page,
        'adverseEvent': event,
        'tableLocation': location,
        'frequencyWord': band,
        'frequencyPercent': percent,
        'evidenceQuote': event,
    }


def test_column_cell_takes_the_band_of_the_printed_header():
    # Invega p11 continues p9's table; v8 gives "column 3/4/5" without the band; SOC is column 1
    rows = pl.DataFrame([
        _cell(11, 'transaminases increased', 'Hepatobiliary disorders, column 3'),
        _cell(11, 'gamma-glutamyltransferase increased', 'Hepatobiliary disorders, column 4'),
        _cell(11, 'jaundice', 'Hepatobiliary disorders, column 5'),
        _cell(9, 'bronchitis', 'Infections and infestations, column 2'),
        _cell(11, 'hepatic enzyme increased', 'Hepatobiliary disorders, column 4', 'common'),
        _cell(11, 'fall', 'Injury, column 9'),
        _cell(11, 'rash', 'Skin and subcutaneous tissue disorders'),
    ])
    banded = column_bands(rows, _invega_units({9: INVEGA_P9_ALT, 11: INVEGA_P11_ALT}))
    assert banded['frequencyWord'].to_list() == ['common', 'uncommon', 'rare', 'very common', 'common', None, None]


def test_column_cell_with_a_percentage_takes_no_band():
    # a column of a percentage table is an arm (Invega p11 "column 3" at 2.0% would be placebo), not a band
    rows = pl.DataFrame([_cell(11, 'transaminases increased', 'Hepatobiliary disorders, column 3', percent=2.0)])
    banded = column_bands(rows, _invega_units({9: INVEGA_P9_ALT, 11: INVEGA_P11_ALT}))
    assert banded['frequencyWord'].to_list() == [None]


def test_column_cell_takes_no_header_printed_after_it_on_its_page():
    # Invega p11 continues p9's table; a header printed below the cell on p11 heads another table
    header = INVEGA_P9_ALT[INVEGA_P9_ALT.index('System Organ') :].replace('Very \ncommon\nCommon ', '')
    p11 = f'{INVEGA_P11_ALT}\nTable 3 {header}'
    rows = pl.DataFrame([
        _cell(11, 'transaminases increased', 'Hepatobiliary disorders, column 3'),
        _cell(11, 'bronchitis', 'Infections and infestations, column 3'),
        _cell(11, 'jaundice', 'Hepatobiliary disorders, column 5'),
    ])
    banded = column_bands(rows, _invega_units({9: INVEGA_P9_ALT, 11: p11}))
    # the cell after p11's header takes its column; the cells before it take p9's; an unfound quote takes p9's too
    assert banded['frequencyWord'].to_list() == ['common', 'rare', 'rare']
    assert column_bands(rows, _invega_units({11: p11}))['frequencyWord'].to_list() == [None, 'rare', None]


def test_column_cell_without_a_printed_header_keeps_no_band():
    rows = pl.DataFrame([_cell(11, 'jaundice', 'Hepatobiliary disorders, column 5')])
    # the frequency definitions name the bands, but no system organ class column heads them
    intro = INVEGA_P9_ALT[: INVEGA_P9_ALT.index('System Organ')]
    for units in (_invega_units({11: INVEGA_P11_ALT}), _invega_units({9: intro, 11: INVEGA_P11_ALT})):
        assert column_bands(rows, units)['frequencyWord'].to_list() == [None]


def test_unnamed_includes_footnote_goes_to_its_marked_row():
    # Tecentriq p22-23: "Includes reports of ..." names no subject; the mark links it to its row
    note = {'marker': 'ac', 'text': TECENTRIQ_AC, 'page': 23}
    units = units_frame([
        Unit('t-22', TECVAYLI, f'{TECVAYLI}#0', 22, b'', 'Renal and urinary disorders Proteinuriaac', False),
        Unit('t-23', TECVAYLI, f'{TECVAYLI}#0', 23, b'', f'ac {TECENTRIQ_AC}', False),
    ])
    contexts = pl.DataFrame(
        [_member_context(22, 'Proteinuria', notes=[note]), _member_context(22, 'Haematuria')], schema=MEMBER_COLUMNS
    )
    expanded = footnote_members(contexts, footnotes([_tecvayli_note(23, 'ac', TECENTRIQ_AC)]), units)
    assert [r[:3] for r in _members(expanded)] == [(23, 'protein urine present', 'Proteinuria')]


@pytest.mark.parametrize(
    ('text', 'clauses'),
    [
        (TECENTRIQ_AC, [(None, ['proteinuria', 'protein urine present'])]),
        (
            'Sepsis includes bacteraemia, sepsis, and septic shock',
            [('Sepsis', ['bacteraemia', 'sepsis', 'septic shock'])],
        ),
        ('Not observed in INVEGA clinical studies', []),
        (
            'Pneumonitis includes pneumonitis (interstitial, organising) and alveolitis',
            [('Pneumonitis', ['pneumonitis (interstitial, organising)', 'alveolitis'])],
        ),
        # phrases about events are no members (004480, 005182, 005865 and common dagger footnotes)
        ('Including fatal outcome', []),
        ('Includes events with fatal outcome', []),
        ('Includes grade 3 and 4 events', []),
        (
            (
                'Haemorrhage includes serious and potentially fatal haemorrhagic events such as gastrointestinal '
                'haemorrhage, pulmonary haemorrhage and intracranial haemorrhage'
            ),
            [('Haemorrhage', ['gastrointestinal haemorrhage', 'pulmonary haemorrhage', 'intracranial haemorrhage'])],
        ),
        (
            'Includes the preferred term of neutropenic colitis and events reported as typhlitis',
            [(None, ['neutropenic colitis'])],
        ),
        (
            (
                'Hypogammaglobulinaemia includes patients with adverse events of hypogammaglobulinaemia, '
                'hypoglobulinaemia, immunoglobulins decreased; and/or patients with laboratory IgG levels below '
                '400 mg/dL following treatment with TECVAYLI.'
            ),
            [('Hypogammaglobulinaemia', ['hypoglobulinaemia', 'immunoglobulins decreased'])],
        ),
        ('Including cytokine release syndrome with frequency uncommon', []),
        ('Includes multiple adverse reaction terms.', []),
        (
            (
                'Infusion-related reaction includes terms determined by investigators to be related to infusion, '
                'see below.'
            ),
            [],
        ),
        # lead-ins naming the terms (005493, 004976, 005652) are not part of the first member
        (
            'Aseptic meningitis includes preferred terms of meningitis chemical',
            [('Aseptic meningitis', ['meningitis chemical'])],
        ),
        (
            (
                '"Peripheral neuropathy" combined AE term includes the following preferred terms (PTs): Neuropathy '
                'peripheral, Peripheral sensory neuropathy, Polyneuropathy'
            ),
            [('Peripheral neuropathy', ['Neuropathy peripheral', 'Peripheral sensory neuropathy', 'Polyneuropathy'])],
        ),
        (
            (
                'Meningococcal infection includes the following group of PTs: meningococcal infection, meningococcal '
                'sepsis, meningitis meningococcal.'
            ),
            [
                (
                    'Meningococcal infection',
                    ['meningococcal infection', 'meningococcal sepsis', 'meningitis meningococcal'],
                )
            ],
        ),
        # "and"/"or" inside parentheses, an "including" inside parentheses and a following sentence (004759, 004452)
        (
            (
                'Includes: respiratory tract infection (viral, bacterial or unspecified), sinusitis (including acute), '
                'rhinitis'
            ),
            [
                (
                    None,
                    [
                        'respiratory tract infection (viral, bacterial or unspecified)',
                        'sinusitis (including acute)',
                        'rhinitis',
                    ],
                )
            ],
        ),
        ('serious infections (including fatal infections, which occurred rarely) have been reported', []),
        (
            'Includes rib fracture, hip fracture, tibia fracture. See below',
            [(None, ['rib fracture', 'hip fracture', 'tibia fracture'])],
        ),
        (
            'Infections includes common infections such as bronchitis, cheilitis, and urinary tract infection.',
            [('Infections', ['bronchitis', 'cheilitis', 'urinary tract infection'])],
        ),
        # Revlimid p37: "PT" names a preferred term, the parent itself
        (
            'Leucopenia includes PT leucopenia and white blood cell count decreased',
            [('Leucopenia', ['leucopenia', 'white blood cell count decreased'])],
        ),
    ],
)
def test_includes_clauses(text, clauses):
    assert includes_clauses(text) == clauses


CAPECITABINE_P16 = (
    'Body system Very Common Uncommon Rare/Very rare common General Fatigue, Asthenia Pyrexia, Oedema Oedema, Chills, '
    'disorders and peripheral, Influenza-like administration Malaise, Chest pain illness, Rigors '
    'Capecitabine in combination therapy Table 5 lists ADRs associated with the use of capecitabine in combination '
    'with different chemotherapy regimens in multiple indications. ADRs are added to the appropriate frequency '
    'grouping according to the highest incidence seen in any of the major clinical trials and are only added when '
    'they were seen in addition to those seen with capecitabine monotherapy or seen at a higher frequency grouping '
    'compared to capecitabine monotherapy (see table 4). Table 5 Summary of related ADRs reported in patients treated '
    'with capecitabine in combination treatment Infections and infestations Herpes zoster, Urinary tract infection'
)
CAPECITABINE_P17 = 'Hypocalcaemia, Hyperglycaemia Psychiatric - Sleep disorder, Anxiety disorders Nervous system'


def test_a_table_referred_to_after_the_next_one_opens_does_not_reopen():
    # Capecitabine Medac p16: Table 4 ends at the top, Table 5 opens, then "(see table 4)"; p17 continues Table 5
    rows = [
        _placed(15, 'Haemoptysis', 'Haemoptysis', 'Table 4'),
        _placed(16, 'Fatigue', 'Fatigue, Asthenia', 'Table 4'),
        _placed(16, 'Herpes zoster', 'Herpes zoster', 'Table 5'),
        _placed(17, 'Hypocalcaemia', 'Hypocalcaemia', None),
    ]
    units = _revlimid_units({15: 'Haemoptysis', 16: CAPECITABINE_P16, 17: CAPECITABINE_P17})
    carried = carry_table_numbers(pl.DataFrame(rows), units)
    assert carried['tableNumber'].to_list() == ['Table 4', 'Table 4', 'Table 5', 'Table 5']
