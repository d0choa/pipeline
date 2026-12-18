import json

import polars as pl
import pytest

from pts.transformers.clinical_mira.side_effects.layers import grounded_frames, units_frame
from pts.transformers.clinical_mira.side_effects.structure import (
    FOOTNOTE_REACH,
    footnote_says,
    footnotes_frame,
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


def test_cross_page_join_needs_same_table_number():
    rows = footnotes([footnote(TECENTRIQ, 23, 'Table 3', 'ac', TECENTRIQ_AC)])
    frame = resolve_footnotes(contexts([context(TECENTRIQ, 22, 'Proteinuria', None, ['ac'])]), rows)
    assert resolved(frame) == {'Proteinuria': ([], ['ac'])}
    # nor a footnote without a table number, nor one of another table
    rows = footnotes([
        footnote(TECENTRIQ, 23, None, 'ac', TECENTRIQ_AC),
        footnote(TECENTRIQ, 23, 'Table 4', 'ac', TECENTRIQ_AC),
    ])
    frame = resolve_footnotes(contexts([context(TECENTRIQ, 22, 'Proteinuria', 'Table 3', ['ac'])]), rows)
    assert resolved(frame) == {'Proteinuria': ([], ['ac'])}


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
