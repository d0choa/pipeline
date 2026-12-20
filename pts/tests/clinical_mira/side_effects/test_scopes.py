import json

import polars as pl
import pytest

from pts.transformers.clinical_mira.side_effects.layers import units_frame
from pts.transformers.clinical_mira.side_effects.scopes import (
    LEVELS,
    SCOPES_SCHEMA,
    carry_scopes,
    is_subheading,
    label_defaults,
    names_another_trial,
    scopes_frame,
    trial_names,
)
from pts.transformers.clinical_mira.side_effects.units import Unit

# page excerpts in pdfium's text, from the labels' product information
SPRYCEL = 'EMEA/H/C/000709'
SPRYCEL_OPENING = (
    'The data described below reflect the exposure to SPRYCEL as single-agent therapy at all doses tested in '
    'clinical studies (N=2,900), including 324 adult patients with newly diagnosed chronic phase CML, 2,388 adult '
    'patients with imatinib-resistant or -intolerant chronic or advanced phase CML or Ph+ ALL, and 188 paediatric '
    'patients.'
)
SPRYCEL_INTRO = (
    'The following adverse reactions, excluding laboratory abnormalities, were reported in patients treated with '
    'SPRYCEL used as single-agent therapy in clinical studies and post-marketing experience (Table 5).'
)
SPRYCEL_P13 = (
    '4.8 Undesirable effects\nSummary of the safety profile\nThe data described below reflect the exposure to \n'
    'SPRYCEL as single-agent therapy at all doses tested \nin clinical studies (N=2,900), including 324 adult '
    'patients with newly diagnosed chronic phase CML, \n2,388 adult patients with imatinib-resistant or '
    '-intolerant chronic or advanced phase CML or \nPh+ ALL, and 188 paediatric patients.\n'
    'Tabulated list of adverse reactions\nThe following adverse reactions, excluding laboratory abnormalities, '
    'were reported in patients treated \nwith SPRYCEL used as single-agent therapy in clinical studies and '
    'post-marketing experience \n(Table 5).\nTable 5: Tabulated summary of adverse reactions\n'
)
SPRYCEL_P15 = (
    'Skin and subcutaneous tissue disorders\nVery common skin rash\nCommon alopecia, dermatitis (including eczema), '
    'pruritus, acne, dry skin, urticaria, \nhyperhidrosis\nMusculoskeletal and connective tissue disorders\n'
    'Common arthralgia, myalgia, muscular weakness, musculoskeletal stiffness, muscle spasm\n'
)

OPDIVO = 'EMEA/H/C/003985'
OPDIVO_MONO = 'Nivolumab as monotherapy (see section 4.2)'
OPDIVO_COMBINED = 'Nivolumab in combination with ipilimumab (with or without chemotherapy)'
OPDIVO_REFER = (
    'When nivolumab is administered in combination, refer to the SmPC for the other therapeutic agents for '
    'additional information on the safety profile, prior to initiation of treatment.'
)
OPDIVO_TABLE_18 = 'Table 18: Adverse reactions with nivolumab monotherapy'
OPDIVO_AFTER_18 = (
    'Adverse reaction frequencies presented in Table 18 may not be fully attributable to nivolumab alone but may '
    'contain contributions from the underlying disease.'
)
OPDIVO_P26 = (
    '4.8 Undesirable effects\nNivolumab as monotherapy (see section 4.2) \nSummary of the safety profile\n'
    'Tabulated summary of adverse reactions \nTable 18: Adverse reactions with nivolumab monotherapy\n'
    'Nivolumab monotherapy\nInfections and infestations\nVery common upper respiratory tract infection\n'
)
OPDIVO_P27 = (
    'Nivolumab monotherapy\nNervous system disorders\nVery common headache\nCommon peripheral neuropathy, dizziness\n'
)
OPDIVO_P28 = (
    'Nivolumab monotherapy\nRenal and urinary disorders\nCommon renal failure (including acute kidney injury)a\n'
    'Adverse reaction frequencies presented in Table 18 may not be fully attributable to nivolumab alone but may '
    'contain \ncontributions from the underlying disease.\n'
    'Nivolumab in combination with other therapeutic agents (see section 4.2) \nSummary of the safety profile \n'
    'When nivolumab is administered in combination, refer to the SmPC for the other therapeutic agents \n'
    'for additional information on the safety profile, prior to initiation of treatment.\n'
    'Nivolumab in combination with ipilimumab (with or without chemotherapy) \n'
)
OPDIVO_P30 = (
    'Table 19: Adverse reactions with nivolumab in combination with other therapeutic agents\n'
    'Infections and infestations\nCommon pneumonia, bronchitis, \nconjunctivitis\n'
)

CAPECITABINE = 'EMEA/H/C/002386'
CAPECITABINE_TABLE_5 = 'Table 5 Summary of related ADRs reported in patients treated with capecitabine monotherapy'
CAPECITABINE_P13 = (
    'Capecitabine monotherapy \nTable 5 lists ADRs associated with the use of capecitabine monotherapy based on a '
    'pooled analysis of \nsafety data from three major studies including over 1900 patients.\n'
    'Table 5 Summary of related ADRs reported in patients treated with capecitabine monotherapy\n'
    'Infections and \ninfestations\n- Herpes viral \ninfection, \nNasopharyngitis, \n'
)
CAPECITABINE_P14 = (
    'Body System Very Common\nAll grades\nImmune system \ndisorders\n- - Hypersensitivity Angioedema (rare)\n'
    'Metabolism and \nnutrition \ndisorders\nAnorexia Dehydration, \nWeight decreased\n'
)
CAPECITABINE_LIST = (
    'In addition to the ADRs described in tables 4 and 5, the following ADRs with an incidence of less than 0.1% '
    'were associated with the use of capecitabine monotherapy based on a pooled analysis from clinical safety data '
    'from 7 clinical trials including 949 patients'
)

STRUCTURE = pl.List(pl.Struct({'marker': pl.String, 'text': pl.String, 'page': pl.Int64}))
CONTEXTS = {
    'emaProductNumber': pl.String,
    'smpcId': pl.String,
    'page': pl.Int64,
    'adverseEvent': pl.String,
    'evidenceQuote': pl.String,
    'tableNumber': pl.String,
    'tableCaption': pl.String,
    'columnHeader': pl.String,
    'rowFootnotes': STRUCTURE,
}
CARRIED = [
    'footnoteText',
    'columnText',
    'captionText',
    'headingText',
    'sectionText',
    'captionSource',
    'headingSource',
    'sectionSource',
]


def _unit(product: str, page: int, text: str, smpc: int = 0) -> Unit:
    return Unit(f'{product}#{smpc}-{page}', product, f'{product}#{smpc}', page, b'', text, False)


def _statement(text: str, treatment: str | None, applies_to: str, source: str | None = None) -> dict:
    return {'text': text, 'treatment': treatment, 'source': source, 'applies_to': applies_to}


def _extractions(rows: list[tuple[str, int, list[dict]]]) -> pl.DataFrame:
    return pl.DataFrame(
        [
            {
                'unit_key': k,
                'run': r,
                'output': json.dumps({'adverse_events': [], 'footnotes': [], 'scope_statements': s}),
                'error': None,
            }
            for k, r, s in rows
        ],
        schema={'unit_key': pl.String, 'run': pl.Int64, 'output': pl.String, 'error': pl.String},
    )


def _scopes(units: list[Unit], statements: dict[str, list[dict]]) -> pl.DataFrame:
    """The statements given by all three runs of their unit."""
    rows = [(key, run, found) for key, found in statements.items() for run in (1, 2, 3)]
    return scopes_frame(_extractions(rows), units_frame(units), runs=3)


def _context(
    product: str,
    page: int,
    event: str,
    quote: str,
    table: str | None = None,
    caption: str | None = None,
    smpc: int = 0,
) -> dict:
    return {
        'emaProductNumber': product,
        'smpcId': f'{product}#{smpc}',
        'page': page,
        'adverseEvent': event,
        'evidenceQuote': quote,
        'tableNumber': table,
        'tableCaption': caption,
        'columnHeader': None,
        'rowFootnotes': [],
    }


def _carried(contexts: list[dict], units: list[Unit], scopes: pl.DataFrame) -> dict[str, dict]:
    frame = carry_scopes(pl.DataFrame(contexts, schema=CONTEXTS), scopes, units_frame(units))
    assert frame.columns == [*CONTEXTS, *CARRIED]
    return {row['adverseEvent']: {c: row[c] for c in CARRIED} for row in frame.iter_rows(named=True)}


def test_levels_nearest_first():
    assert LEVELS == ('row', 'footnote', 'column', 'caption', 'heading', 'section', 'main_regimen', 'indication')


def test_scopes_kept_by_run_majority():
    units = [_unit(SPRYCEL, 13, SPRYCEL_P13)]
    key = units[0].unit_key
    section = _statement(SPRYCEL_OPENING, 'SPRYCEL as single-agent therapy', 'section', 'clinical_trial')
    caption = _statement(SPRYCEL_INTRO, 'SPRYCEL used as single-agent therapy', 'Table 5')
    misread = _statement(SPRYCEL_INTRO, 'SPRYCEL used as single-agent therapy', 'following text')
    extractions = _extractions([(key, 1, [section, caption]), (key, 2, [section]), (key, 3, [caption, misread])])
    scopes = scopes_frame(extractions, units_frame(units), runs=3)

    assert scopes.schema == SCOPES_SCHEMA
    assert scopes.select('appliesTo', 'level', 'tableKey', 'treatment', 'source', 'agreement').rows() == [
        ('section', 'section', None, 'SPRYCEL as single-agent therapy', 'clinical_trial', pytest.approx(2 / 3)),
        ('table5', 'caption', 'table5', 'SPRYCEL used as single-agent therapy', None, pytest.approx(2 / 3)),
    ]
    opening, intro = scopes['position'].to_list()
    assert 0 < opening < intro


def test_scope_mode_over_runs_and_position_when_not_found():
    units = [_unit(SPRYCEL, 13, SPRYCEL_P13)]
    key = units[0].unit_key
    stated = _statement(SPRYCEL_INTRO, 'SPRYCEL used as single-agent therapy', 'TABLE 5.')
    unstated = stated | {'treatment': None}
    elsewhere = _statement(OPDIVO_MONO, 'Nivolumab as monotherapy', 'following text')
    extractions = _extractions([
        (key, 1, [stated, elsewhere]),
        (key, 2, [unstated, elsewhere]),
        (key, 3, [unstated | {'text': f' {SPRYCEL_INTRO}  '}]),
    ])
    scopes = scopes_frame(extractions, units_frame(units), runs=3)

    # not found, a following-text statement is at the end of its page: it never applies above it
    assert scopes.select('appliesTo', 'text', 'treatment', 'position').rows() == [
        ('table5', SPRYCEL_INTRO, None, ' '.join(SPRYCEL_P13.lower().split()).index('the following')),
        ('following text', OPDIVO_MONO, 'Nivolumab as monotherapy', len(' '.join(SPRYCEL_P13.lower().split()))),
    ]


def test_section_scope_covers_later_pages():
    units = [_unit(SPRYCEL, 13, SPRYCEL_P13), _unit(SPRYCEL, 15, SPRYCEL_P15)]
    scopes = _scopes(
        units, {units[0].unit_key: [_statement(SPRYCEL_OPENING, 'SPRYCEL as single-agent therapy', 'section')]}
    )
    carried = _carried(
        [_context(SPRYCEL, 15, 'Arthralgia', 'Common arthralgia, myalgia', table='Table 5')], units, scopes
    )

    assert carried['Arthralgia']['sectionText'] == 'SPRYCEL as single-agent therapy'
    assert carried['Arthralgia']['headingText'] is None


def test_section_scope_is_not_carried_backwards():
    units = [_unit(SPRYCEL, 13, SPRYCEL_P13), _unit(SPRYCEL, 15, SPRYCEL_P15)]
    scopes = _scopes(
        units, {units[1].unit_key: [_statement(SPRYCEL_OPENING, 'SPRYCEL as single-agent therapy', 'section')]}
    )
    carried = _carried([_context(SPRYCEL, 13, 'Skin rash', '4.8 Undesirable effects')], units, scopes)
    assert carried['Skin rash']['sectionText'] is None


OPDIVO_UNITS = [
    _unit(OPDIVO, p, t) for p, t in ((26, OPDIVO_P26), (27, OPDIVO_P27), (28, OPDIVO_P28), (30, OPDIVO_P30))
]


def test_heading_scope_ends_at_next_heading():
    scopes = _scopes(
        OPDIVO_UNITS,
        {
            OPDIVO_UNITS[0].unit_key: [_statement(OPDIVO_MONO, 'Nivolumab as monotherapy', 'following text')],
            OPDIVO_UNITS[2].unit_key: [
                _statement(OPDIVO_COMBINED, 'nivolumab in combination with ipilimumab', 'following text')
            ],
        },
    )
    carried = _carried(
        [
            _context(OPDIVO, 27, 'Headache', 'Very common headache', table='Table 18'),
            _context(OPDIVO, 28, 'Renal failure', 'Common renal failure (including acute kidney injury)', 'Table 18'),
            _context(OPDIVO, 30, 'Pneumonia', 'Common pneumonia, bronchitis', table='Table 19'),
        ],
        OPDIVO_UNITS,
        scopes,
    )

    assert carried['Headache']['headingText'] == 'Nivolumab as monotherapy'
    assert carried['Renal failure']['headingText'] == 'Nivolumab as monotherapy'
    assert carried['Pneumonia']['headingText'] == 'nivolumab in combination with ipilimumab'


def test_section_statement_ends_heading():
    scopes = _scopes(
        OPDIVO_UNITS,
        {
            OPDIVO_UNITS[0].unit_key: [_statement(OPDIVO_MONO, 'Nivolumab as monotherapy', 'following text')],
            OPDIVO_UNITS[2].unit_key: [_statement(OPDIVO_REFER, 'nivolumab administered in combination', 'section')],
        },
    )
    carried = _carried(
        [
            _context(OPDIVO, 27, 'Headache', 'Very common headache', table='Table 18'),
            _context(OPDIVO, 30, 'Pneumonia', 'Common pneumonia, bronchitis', table='Table 19'),
        ],
        OPDIVO_UNITS,
        scopes,
    )

    assert carried['Headache']['headingText'] == 'Nivolumab as monotherapy'
    assert carried['Headache']['sectionText'] is None
    assert carried['Pneumonia']['headingText'] is None
    assert carried['Pneumonia']['sectionText'] == 'nivolumab administered in combination'


def test_caption_scope_by_table_number_on_continued_page():
    units = [_unit(CAPECITABINE, 13, CAPECITABINE_P13), _unit(CAPECITABINE, 14, CAPECITABINE_P14)]
    scopes = _scopes(
        units, {units[0].unit_key: [_statement(CAPECITABINE_TABLE_5, 'capecitabine monotherapy', 'Table 5')]}
    )
    carried = _carried(
        [
            _context(CAPECITABINE, 14, 'Dehydration', 'Anorexia Dehydration', table='Table 5'),
            _context(CAPECITABINE, 14, 'Angioedema', 'Hypersensitivity Angioedema (rare)', table='Table 6'),
            _context(CAPECITABINE, 14, 'Anorexia', 'Anorexia', table=None),
        ],
        units,
        scopes,
    )

    assert carried['Dehydration']['captionText'] == 'capecitabine monotherapy'
    assert carried['Dehydration']['captionSource'] is None
    assert carried['Angioedema']['captionText'] is None
    assert carried['Anorexia']['captionText'] is None


def test_own_caption_wins_and_gives_its_source():
    units = [_unit(CAPECITABINE, 13, CAPECITABINE_P13), _unit(CAPECITABINE, 14, CAPECITABINE_P14)]
    scopes = _scopes(
        units, {units[0].unit_key: [_statement(CAPECITABINE_TABLE_5, 'capecitabine monotherapy', 'Table 5')]}
    )
    carried = _carried(
        [
            _context(CAPECITABINE, 14, 'Dehydration', 'Anorexia Dehydration', 'Table 5', CAPECITABINE_TABLE_5),
            _context(CAPECITABINE, 18, 'Cardiomyopathy', 'cardiomyopathy', None, CAPECITABINE_LIST),
            _context(SPRYCEL, 15, 'Skin rash', 'Very common skin rash', 'Table 5', SPRYCEL_INTRO),
        ],
        units,
        scopes,
    )

    assert carried['Dehydration']['captionText'] == CAPECITABINE_TABLE_5
    assert carried['Dehydration']['captionSource'] is None
    assert carried['Cardiomyopathy']['captionText'] == CAPECITABINE_LIST
    assert carried['Cardiomyopathy']['captionSource'] == 'clinical_trial'
    assert carried['Skin rash']['captionSource'] is None  # both sources named


def test_statement_naming_both_sources_has_no_source():
    units = [_unit(SPRYCEL, 13, SPRYCEL_P13), _unit(SPRYCEL, 15, SPRYCEL_P15)]
    key = units[0].unit_key
    intro = _statement(SPRYCEL_INTRO, 'SPRYCEL used as single-agent therapy', 'Table 5', 'postmarketing')
    opening = _statement(SPRYCEL_OPENING, 'SPRYCEL as single-agent therapy', 'section', 'clinical_trial')
    scopes = _scopes(units, {key: [opening, intro]})

    assert scopes.select('level', 'source').rows() == [('section', 'clinical_trial'), ('caption', None)]
    carried = _carried([_context(SPRYCEL, 15, 'Arthralgia', 'Common arthralgia', table='Table 5')], units, scopes)
    assert carried['Arthralgia']['captionText'] == 'SPRYCEL used as single-agent therapy'
    assert carried['Arthralgia']['captionSource'] is None
    assert carried['Arthralgia']['sectionSource'] == 'clinical_trial'


def test_both_sources_found_across_a_line_break():
    """A statement copied with the PDF's line break inside "clinical studies" still names both sources."""
    units = [_unit(SPRYCEL, 13, SPRYCEL_P13)]
    broken = SPRYCEL_INTRO.replace('clinical studies', 'clinical \nstudies')
    scopes = _scopes(units, {units[0].unit_key: [_statement(broken, None, 'Table 5', 'postmarketing')]})
    assert scopes['source'].to_list() == [None]
    carried = _carried([_context(SPRYCEL, 15, 'Skin rash', 'Very common skin rash', 'Table 5', broken)], units, scopes)
    assert carried['Skin rash']['captionSource'] is None


def test_own_caption_naming_both_sources_ignores_a_statement_s_source():
    """C3: an own caption naming both sources states none; a caption statement's source does not fill it."""
    units = [_unit(SPRYCEL, 13, SPRYCEL_P13)]
    table_5 = _statement('Table 5: Tabulated summary of adverse reactions', None, 'Table 5', 'postmarketing')
    scopes = _scopes(units, {units[0].unit_key: [table_5]})
    carried = _carried(
        [
            _context(SPRYCEL, 15, 'Skin rash', 'Very common skin rash', 'Table 5', SPRYCEL_INTRO),
            _context(SPRYCEL, 15, 'Alopecia', 'Common alopecia', 'Table 5'),
        ],
        units,
        scopes,
    )
    assert carried['Skin rash']['captionSource'] is None
    assert carried['Alopecia']['captionSource'] == 'postmarketing'


def test_treatment_and_source_carry_apart():
    """A later statement stating only a treatment keeps the earlier source, and one stating only a source keeps the
    earlier treatment."""
    sjs = (
        'In the post-marketing setting, individual cases of Stevens-Johnson syndrome have been reported. It could not '
        'be determined whether these mucocutaneous adverse reactions were directly related to SPRYCEL or to '
        'concomitant medicinal product.'
    )
    p15 = f'{SPRYCEL_P15}Rare leukocytoclastic vasculitis, skin fibrosis\n{sjs}\nNot known Stevens-Johnson syndrome\n'
    units = [_unit(SPRYCEL, 13, SPRYCEL_P13), _unit(SPRYCEL, 15, p15)]
    scopes = _scopes(
        units,
        {
            units[0].unit_key: [
                _statement(SPRYCEL_OPENING, 'SPRYCEL as single-agent therapy', 'following text', 'clinical_trial'),
                _statement(SPRYCEL_INTRO, 'SPRYCEL used as single-agent therapy', 'following text', 'postmarketing'),
            ],
            units[1].unit_key: [_statement(sjs, None, 'following text', 'postmarketing')],
        },
    )
    carried = _carried(
        [
            _context(SPRYCEL, 15, 'Arthralgia', 'Common arthralgia, myalgia', table='Table 5'),
            _context(SPRYCEL, 15, 'Stevens-Johnson syndrome', 'Not known Stevens-Johnson syndrome', table='Table 5'),
        ],
        units,
        scopes,
    )

    # the introducing sentence names both sources, so it states only a treatment
    assert carried['Arthralgia']['headingText'] == 'SPRYCEL used as single-agent therapy'
    assert carried['Arthralgia']['headingSource'] == 'clinical_trial'
    assert carried['Stevens-Johnson syndrome']['headingText'] == 'SPRYCEL used as single-agent therapy'
    assert carried['Stevens-Johnson syndrome']['headingSource'] == 'postmarketing'


def test_section_statement_ends_heading_per_field():
    scopes = _scopes(
        OPDIVO_UNITS,
        {
            OPDIVO_UNITS[0].unit_key: [
                _statement(OPDIVO_MONO, 'Nivolumab as monotherapy', 'following text', 'clinical_trial')
            ],
            OPDIVO_UNITS[2].unit_key: [_statement(OPDIVO_REFER, 'nivolumab administered in combination', 'section')],
        },
    )
    carried = _carried([_context(OPDIVO, 30, 'Pneumonia', 'Common pneumonia', table='Table 19')], OPDIVO_UNITS, scopes)

    assert carried['Pneumonia']['headingText'] is None
    assert carried['Pneumonia']['headingSource'] == 'clinical_trial'


def test_caption_after_table_applies():
    after = {OPDIVO_UNITS[2].unit_key: [_statement(OPDIVO_TABLE_18, 'nivolumab monotherapy', 'Table 18')]}
    headache = [_context(OPDIVO, 27, 'Headache', 'Very common headache', table='Table 18')]
    assert _carried(headache, OPDIVO_UNITS, _scopes(OPDIVO_UNITS, after))['Headache']['captionText'] == (
        'nivolumab monotherapy'
    )


def test_attribution_disclaimer_states_no_treatment():
    # Opdivo: the rates "may not be fully attributable to nivolumab alone": a disclaimer, not the table's regimen
    after = {OPDIVO_UNITS[2].unit_key: [_statement(OPDIVO_AFTER_18, 'nivolumab alone', 'Table 18')]}
    headache = [_context(OPDIVO, 27, 'Headache', 'Very common headache', table='Table 18')]
    scopes = _scopes(OPDIVO_UNITS, after)
    assert scopes['treatment'].to_list() == [None]
    assert _carried(headache, OPDIVO_UNITS, scopes)['Headache']['captionText'] is None

    before = {OPDIVO_UNITS[0].unit_key: [_statement(OPDIVO_TABLE_18, 'nivolumab as monotherapy', 'Table 18')]}
    carried = _carried(headache, OPDIVO_UNITS, _scopes(OPDIVO_UNITS, after | before))
    assert carried['Headache']['captionText'] == 'nivolumab as monotherapy'


def test_scope_on_another_smpc_not_carried():
    units = [_unit(SPRYCEL, 13, SPRYCEL_P13, smpc=1), _unit(SPRYCEL, 15, SPRYCEL_P15)]
    scopes = _scopes(
        units,
        {
            units[0].unit_key: [
                _statement(SPRYCEL_OPENING, 'SPRYCEL as single-agent therapy', 'section'),
                _statement(SPRYCEL_INTRO, 'SPRYCEL used as single-agent therapy', 'Table 5'),
            ]
        },
    )
    carried = _carried([_context(SPRYCEL, 15, 'Arthralgia', 'Common arthralgia', table='Table 5')], units, scopes)
    assert carried['Arthralgia'] == dict.fromkeys(CARRIED)


def test_footnote_and_column_texts():
    context = _context(OPDIVO, 27, 'Rhabdomyolysis', 'Very common headache', table='Table 18') | {
        'columnHeader': 'Nivolumab monotherapy',
        'rowFootnotes': [
            {
                'marker': 'a',
                'text': 'Fatal cases have been reported in completed or ongoing clinical studies.',
                'page': 28,
            },
            {'marker': 'd', 'text': 'Reported also in studies outside the pooled dataset.', 'page': 28},
        ],
    }
    carried = _carried([context], OPDIVO_UNITS, _scopes([], {}))
    assert carried['Rhabdomyolysis']['footnoteText'] == (
        'Fatal cases have been reported in completed or ongoing clinical studies.'
    )
    assert carried['Rhabdomyolysis']['columnText'] == 'Nivolumab monotherapy'


def test_carry_scopes_on_empty_frames():
    frame = carry_scopes(pl.DataFrame(schema=CONTEXTS), _scopes([], {}), units_frame([]))
    assert frame.height == 0
    assert frame.columns == [*CONTEXTS, *CARRIED]


IBRANCE = 'EMEA/H/C/003853'
KEYTRUDA = 'EMEA/H/C/003820'
THIOTEPA_RIEMSER = 'EMEA/H/C/005434'
MYOCET = 'EMEA/H/C/000297'
WEGOVY = 'EMEA/H/C/005422'


def test_label_defaults():
    products = pl.DataFrame(
        [
            (IBRANCE, False, 'with letrozole or fulvestrant', False, False, None),
            (KEYTRUDA, True, None, False, False, None),
            (THIOTEPA_RIEMSER, True, None, True, False, 'with other chemotherapy medicinal products'),
            (MYOCET, False, 'with cyclophosphamide', True, False, 'with cyclophosphamide'),
            (WEGOVY, True, None, False, True, None),
            ('EMEA/H/C/000000', None, None, None, None, None),
        ],
        schema={
            'emaProductNumber': pl.String,
            'hasDrugAloneData': pl.Boolean,
            'studiedWith': pl.String,
            'indicationCombinationOnly': pl.Boolean,
            'indicationMonotherapyOnly': pl.Boolean,
            'indicationRegimen': pl.String,
        },
        orient='row',
    )
    defaults = label_defaults(products)

    assert defaults.columns == ['emaProductNumber', 'mainRegimenText', 'indicationText']
    assert defaults.rows() == [
        (IBRANCE, 'with letrozole or fulvestrant', None),
        (KEYTRUDA, None, None),
        (THIOTEPA_RIEMSER, None, None),  # D54: a 4.1 combination read changes nothing on a drug-alone label
        (MYOCET, 'with cyclophosphamide', 'with cyclophosphamide'),
        (WEGOVY, None, 'monotherapy'),
        ('EMEA/H/C/000000', None, None),
    ]


INVEGA = 'EMEA/H/C/000746'
INVEGA_RISPERIDONE = 'Undesirable effects noted with risperidone formulations'
INVEGA_P11 = (
    'Hepatobiliary transaminases gamma-glutamyltran jaundice disorders increased sferase increased, hepatic enzyme '
    'increased Skin and pruritus, rash urticaria, alopecia, angioedema c Not observed in INVEGA clinical studies. '
    f'{INVEGA_RISPERIDONE} Paliperidone is the active metabolite of risperidone. Psychiatric disorders: '
    'sleep-related eating disorder'
)
INVEGA_P11_ALT = (
    'Hepatobiliary \ndisorders\ntransaminases \nincreased\ngamma-glutamyltran\nsferase increased, \nhepatic enzyme '
    '\nincreased\njaundice\nSkin and \nsubcutaneous\npruritus, rash urticaria, alopecia, \nangioedema\n'
    f'c Not observed in INVEGA clinical studies.\n{INVEGA_RISPERIDONE}\nPaliperidone is the active metabolite of '
    'risperidone.\nPsychiatric disorders: sleep-related eating disorder'
)


def test_cell_quote_not_in_the_page_text_is_placed_by_the_pdfium_text():
    # Invega p11: pdfplumber interleaves the lines of the cells, so their quotes are not found and were placed at the
    # page end, after the risperidone statement that follows the table
    unit = Unit(f'{INVEGA}#0-11', INVEGA, f'{INVEGA}#0', 11, b'', INVEGA_P11, False, page_text_alt=INVEGA_P11_ALT)
    scopes = _scopes(
        [unit], {unit.unit_key: [_statement(INVEGA_RISPERIDONE, 'risperidone products', 'following text')]}
    )
    carried = _carried(
        [
            _context(INVEGA, 11, 'GGT increased', 'gamma-glutamyltransferase increased, hepatic enzyme increased'),
            _context(
                INVEGA, 11, 'Sleep-related eating disorder', 'Psychiatric disorders: sleep-related eating disorder'
            ),
            _context(INVEGA, 11, 'Nowhere', 'a quote on neither text'),
        ],
        [unit],
        scopes,
    )
    assert [carried[e]['headingText'] for e in ('GGT increased', 'Sleep-related eating disorder', 'Nowhere')] == [
        None,
        'risperidone products',
        'risperidone products',
    ]


SPRYCEL_COMBINED = (
    'In addition, there were two studies in a total of 161 paediatric patients with Ph+ ALL in which SPRYCEL was '
    'administered in combination with chemotherapy.'
)
SPRYCEL_P18 = (
    'Table 6b: Selected adverse reactions reported in phase III dose-optimisation study: \nAdvanced phase CML and '
    'Ph+ ALLa\n140 mg once daily\nn = 304\nAll grades Grade 3/4\nPreferred term Percent (%) of patients\n'
    'Diarrhoea 28 3\nFluid retention 33 7\nCongestive heart failure 1 0 /cardiac dysfunctionb\n'
    'Pericardial effusion 2 1\nb Includes ventricular dysfunction, cardiac failure, cardiac failure congestive, '
    'cardiomyopathy, congestive cardiomyopathy, \ndiastolic dysfunction, ejection fraction decreased, and '
    'ventricular failure.\nIn addition, there were two studies in a total of 161 paediatric patients with Ph+ ALL '
    'in which \nSPRYCEL was administered in combination with chemotherapy. In the pivotal study, 106 paediatric '
    '\npatients received SPRYCEL in combination with chemotherapy on a continuous dosing regimen.\n'
)


def test_heading_after_a_table_never_reaches_its_rows():
    # Sprycel p18: the paediatric paragraph after Table 6b; the split cell's quote is found on neither text, so it
    # is placed at the page end, after the paragraph
    unit = _unit(SPRYCEL, 18, SPRYCEL_P18)
    scopes = _scopes(
        [unit],
        {unit.unit_key: [_statement(SPRYCEL_COMBINED, 'SPRYCEL in combination with chemotherapy', 'following text')]},
    )
    carried = _carried(
        [
            _context(SPRYCEL, 18, 'Diarrhoea', 'Diarrhoea 28 3', table='Table 6b'),
            _context(SPRYCEL, 18, 'Cardiac dysfunction', 'Congestive heart failure /cardiac dysfunction', 'Table 6b'),
            _context(SPRYCEL, 18, 'Ventricular failure', 'and ventricular failure', table='Table 6b'),
            _context(SPRYCEL, 18, 'Paediatric', 'patients received SPRYCEL in combination with chemotherapy'),
        ],
        [unit],
        scopes,
    )
    assert [carried[e]['headingText'] for e in ('Diarrhoea', 'Cardiac dysfunction', 'Ventricular failure')] == [
        None,
        None,
        None,
    ]
    assert carried['Paediatric']['headingText'] == 'SPRYCEL in combination with chemotherapy'


KEYTRUDA_AXITINIB = (
    'When pembrolizumab is administered in combination with axitinib or lenvatinib, refer to the SmPC for axitinib '
    'or lenvatinib prior to initiation of treatment.'
)
KEYTRUDA_P181 = (
    f'{KEYTRUDA_AXITINIB}\nFor additional lenvatinib safety information related to advanced RCC see the SmPC for '
    'Kisplyx and for EC see the SmPC for Lenvima. Severe hypertension has been reported with lenvatinib.\n'
    'Tabulated summary of adverse reactions\nTable 2: Adverse reactions in patients treated with pembrolizumab\n'
    'Endocrine disorders\nVery common hypothyroidism\n'
)


def test_heading_above_other_text_is_not_a_table_lead_in():
    # Keytruda: the TKI paragraph names a combination, other text follows it, then Table 2 lists every regimen
    unit = _unit(KEYTRUDA, 181, KEYTRUDA_P181)
    scopes = _scopes(
        [unit],
        {
            unit.unit_key: [
                _statement(
                    KEYTRUDA_AXITINIB, 'pembrolizumab in combination with axitinib or lenvatinib', 'following text'
                )
            ]
        },
    )
    carried = _carried(
        [
            _context(KEYTRUDA, 181, 'Hypertension', 'Severe hypertension has been reported with lenvatinib.'),
            _context(KEYTRUDA, 181, 'Hypothyroidism', 'Very common hypothyroidism', table='Table 2'),
        ],
        [unit],
        scopes,
    )
    assert carried['Hypertension']['headingText'] == 'pembrolizumab in combination with axitinib or lenvatinib'
    assert carried['Hypothyroidism']['headingText'] is None


def test_table_lead_in_applies_to_the_table():
    # Capecitabine p13: "Table 5 lists ADRs associated with the use of capecitabine monotherapy" leads into Table 5
    lead = 'Table 5 lists ADRs associated with the use of capecitabine monotherapy'
    units = [_unit(CAPECITABINE, 13, CAPECITABINE_P13), _unit(CAPECITABINE, 14, CAPECITABINE_P14)]
    scopes = _scopes(units, {units[0].unit_key: [_statement(lead, 'capecitabine monotherapy', 'following text')]})
    carried = _carried(
        [
            _context(CAPECITABINE, 13, 'Nasopharyngitis', 'Nasopharyngitis', table='Table 5'),
            _context(CAPECITABINE, 14, 'Dehydration', 'Anorexia Dehydration', table='Table 5'),
        ],
        units,
        scopes,
    )
    assert carried['Nasopharyngitis']['headingText'] == 'capecitabine monotherapy'
    assert carried['Dehydration']['headingText'] == 'capecitabine monotherapy'


REVLIMID = 'EMEA/H/C/000717'
REVLIMID_DVT = (
    'An increased risk of DVT and PE is associated with the use of the combination of lenalidomide with '
    'dexamethasone in patients with multiple myeloma'
)
REVLIMID_P40_ALT = (
    'Description of selected adverse reactions\nVenous thromboembolism\n'
    'An increased risk of DVT and PE is associated with the use of the combination of lenalidomide with \n'
    'dexamethasone in patients with multiple myeloma (see section 4.5).\nMyocardial infarction\n'
    'Myocardial infarction has been reported in patients receiving lenalidomide, particularly in those with known \n'
    'risk factors.\nAllergic reactions and severe skin reactions\n'
    'Cases of allergic reactions including angioedema, anaphylactic reaction and severe cutaneous reactions \n'
    'including SJS, TEN and DRESS have been reported with the use of lenalidomide.\n'
)


def test_each_subheading_of_the_selected_reactions_starts_a_scope():
    # Revlimid p40: pdfplumber's text has no line breaks there; pdfium's has the sub-headings on lines of their own
    flat = ' '.join(REVLIMID_P40_ALT.split())
    unit = Unit(f'{REVLIMID}#0-40', REVLIMID, f'{REVLIMID}#0', 40, b'', flat, False, page_text_alt=REVLIMID_P40_ALT)
    scopes = _scopes(
        [unit], {unit.unit_key: [_statement(REVLIMID_DVT, 'lenalidomide with dexamethasone', 'following text')]}
    )
    carried = _carried(
        [
            _context(REVLIMID, 40, 'DVT', 'An increased risk of DVT and PE'),
            _context(REVLIMID, 40, 'Myocardial infarction', 'Myocardial infarction has been reported'),
            _context(REVLIMID, 40, 'Angioedema', 'Cases of allergic reactions including angioedema'),
        ],
        [unit],
        scopes,
    )
    assert carried['DVT']['headingText'] == 'lenalidomide with dexamethasone'
    assert carried['Myocardial infarction']['headingText'] is None
    assert carried['Angioedema']['headingText'] is None


@pytest.mark.parametrize(
    ('line', 'before', 'after', 'expected'),
    [
        ('Venous thromboembolism', 'Description of selected adverse reactions', 'An increased risk of DVT', True),
        ('Palonosetron: ', 'combination. ', 'Cases of constipation with faecal impaction', True),
        ('dexamethasone in patients with multiple myeloma', 'lenalidomide with ', 'section 4.5).', False),
        ('Table 6b: Selected adverse reactions', 'follow up.', 'Advanced phase CML', False),
        ('risk factors.', 'Myocardial infarction has been', 'Allergic reactions', False),
    ],
)
def test_is_subheading(line, before, after, expected):
    assert is_subheading(line, before, after) is expected


RYBELSUS = 'EMEA/H/C/004953'
RYBELSUS_POOL = (
    'In 10 phase 3a trials, 5 707 patients were exposed to semaglutide alone or in combination with other '
    'glucose-lowering medicinal products.'
)
RYBELSUS_POOL_TREATMENT = 'semaglutide alone or in combination with other glucose-lowering medicinal products'
RYBELSUS_PLUS = 'In PIONEER PLUS when treated with semaglutide 25 mg and 50 mg'
RYBELSUS_SUBCUTANEOUS = (
    'A 2-year clinical trial with subcutaneous semaglutide investigated 3 297 patients with type 2 diabetes, with high '
    'cardiovascular risk, long duration of diabetes and poorly controlled blood glucose.'
)
RYBELSUS_UNITS = [
    _unit(
        RYBELSUS,
        7,
        f'4.8 Undesirable effects Summary of the safety profile {RYBELSUS_POOL} The most frequently '
        'reported adverse reactions in clinical trials were gastrointestinal disorders, including nausea (very '
        'common), diarrhoea (very common) and vomiting (common).',
    ),
    _unit(
        RYBELSUS,
        9,
        f'{RYBELSUS_PLUS} nausea occurred in 27% and 2% and vomiting in 17% and 18% of patients, '
        'respectively. Acute pancreatitis confirmed by adjudication has been reported in phase 3a trials, '
        'semaglutide (<0.1%). In phase 3b cardiovascular outcomes trial SOUL, the frequency of acute pancreatitis '
        'confirmed by adjudication was 0.4%.',
    ),
    _unit(
        RYBELSUS,
        10,
        f'{RYBELSUS_SUBCUTANEOUS} Adjudicated events of diabetic retinopathy complications occurred in '
        'more patients treated with subcutaneous semaglutide (3.0%).',
    ),
]


def test_a_trial_pool_does_not_reach_another_trial():
    scopes = _scopes(
        RYBELSUS_UNITS,
        {
            RYBELSUS_UNITS[0].unit_key: [_statement(RYBELSUS_POOL, RYBELSUS_POOL_TREATMENT, 'section')],
            RYBELSUS_UNITS[1].unit_key: [_statement(RYBELSUS_PLUS, 'semaglutide 25 mg and 50 mg', 'following text')],
            RYBELSUS_UNITS[2].unit_key: [
                _statement(RYBELSUS_SUBCUTANEOUS, 'subcutaneous semaglutide', 'following text')
            ],
        },
    )
    carried = _carried(
        [
            _context(RYBELSUS, 7, 'Nausea', 'including nausea (very common)'),
            _context(RYBELSUS, 9, 'Vomiting', 'vomiting in 17% and 18% of patients'),
            _context(
                RYBELSUS,
                9,
                'Acute pancreatitis',
                'Acute pancreatitis confirmed by adjudication has been reported in phase 3a trials',
            ),
            _context(RYBELSUS, 9, 'Pancreatitis', 'In phase 3b cardiovascular outcomes trial SOUL'),
            _context(RYBELSUS, 10, 'Diabetic retinopathy complications', 'diabetic retinopathy complications occurred'),
        ],
        RYBELSUS_UNITS,
        scopes,
    )
    sections = {event: c['sectionText'] for event, c in carried.items()}
    assert sections == {
        'Nausea': RYBELSUS_POOL_TREATMENT,
        'Vomiting': None,
        'Acute pancreatitis': RYBELSUS_POOL_TREATMENT,
        'Pancreatitis': None,
        'Diabetic retinopathy complications': None,
    }
    assert carried['Vomiting']['headingText'] == 'semaglutide 25 mg and 50 mg'


TECENTRIQ_POOL = (
    'The safety of atezolizumab as monotherapy is based on pooled data in 5 039 patients across multiple tumour types.'
)
IBRANCE = 'EMEA/H/C/003853'
IBRANCE_POOL = (
    'The overall safety profile of IBRANCE is based on pooled data from 872 patients who received palbociclib in '
    'combination with endocrine therapy (N=527 in combination with letrozole and N=345 in combination with '
    'fulvestrant) in randomised clinical studies in HR-positive, HER2-negative advanced or metastatic breast cancer.'
)
IBRANCE_FEBRILE = (
    'Febrile neutropenia has been reported in 0.9% of patients receiving IBRANCE in combination with fulvestrant'
)
RYBELSUS_NAION = (
    'exposure to semaglutide in adults with type 2 diabetes is associated with an approximately two-fold increase in '
    'the relative risk of developing NAION, corresponding to approximately one additional case per 10 000 '
    'person-years of treatment'
)


@pytest.mark.parametrize(
    ('text', 'names', 'expected'),
    [
        # disease and term abbreviations are never trials
        (
            (
                'Hypothyroidism occurred in 17.4% (86/495) of patients who received atezolizumab monotherapy in the '
                'adjuvant NSCLC setting.'
            ),
            (),
            set(),
        ),
        ('Use of atezolizumab in the adjuvant NSCLC setting', (), set()),
        (RYBELSUS_NAION, (), set()),
        ('Non-arteritic anterior ischaemic optic neuropathy (NAION)', (), set()),
        # the brand in capitals is the product, not another trial
        (IBRANCE_FEBRILE, ('Ibrance', 'palbociclib'), set()),
        (IBRANCE_FEBRILE, (), {'IBRANCE'}),
        # letters with digits
        (
            'Of 32 patients in KEYNOTE-087 who proceeded to allogeneic HSCT after treatment with pembrolizumab',
            (),
            {'KEYNOTE-087'},
        ),
        ('in pooled multiple myeloma clinical trials (MM-009 and MM-010)', (), {'MM-009', 'MM-010'}),
        (
            (
                'The safety profile of atezolizumab in the adjuvant setting in the non-small cell lung cancer (NSCLC) '
                'patient population (IMpower010) was generally consistent with the overall pooled monotherapy safety '
                'profile in the advanced setting.'
            ),
            (),
            {'IMpower010'},
        ),
        # five or more capitals, or next to trial, study or phase
        ('In PIONEER PLUS when treated with semaglutide 25 mg and 50 mg', ('Rybelsus', 'semaglutide'), {'PIONEER'}),
        ('In the cardiovascular outcomes trial PIONEER 6', (), {'PIONEER'}),
        ('In phase 3b cardiovascular outcomes trial SOUL', (), {'SOUL'}),
        ('the cardiovascular outcomes SOUL study', (), {'SOUL'}),
        ('Of 14 patients in KEYNOTE-204 who proceeded to allogeneic HSCT', (), {'KEYNOTE-204'}),
        # an abbreviation of four capitals or fewer away from trial, study and phase
        ('aspartate aminotransferase (AST) increased in HR-positive, HER2-negative patients', (), set()),
        # capitals then a number of one or two digits, spaced or hyphenated
        (
            'In STEP 2, retinal disorders were reported by 6.9% of patients treated with semaglutide 2.4 mg',
            ('Wegovy', 'semaglutide'),
            {'STEP'},
        ),
        ('In ZUMA-5, CRS occurred in 77% of patients.', ('Yescarta', 'axicabtagene ciloleucel'), {'ZUMA-5'}),
        ('Of 14 patients in KEYNOTE-10', (), {'KEYNOTE-10'}),
        ('the cardiovascular outcomes trial SUSTAIN-6', (), {'SUSTAIN-6'}),
        # a number that is a rate or part of a molecule's name
        ('AST > 5 x ULN 1.1% 0.5% 1.6% 0.5% 1.6%', (), set()),
        ('Increased heart rate has been observed with GLP-1 receptor agonists.', (), set()),
    ],
)
def test_trial_names(text, names, expected):
    assert trial_names(text, names) == expected


def test_a_trial_pool_reaches_sentences_naming_a_disease_term_or_the_brand():
    assert not names_another_trial(
        TECENTRIQ_POOL,
        'Use of atezolizumab in the adjuvant NSCLC setting',
        'Hyperthyroidism occurred in 6.5% (32/495) of patients who received atezolizumab monotherapy in the '
        'adjuvant NSCLC setting.',
    )
    assert not names_another_trial(RYBELSUS_POOL, None, RYBELSUS_NAION, ('Rybelsus', 'semaglutide'))
    assert not names_another_trial(IBRANCE_POOL, None, IBRANCE_FEBRILE, ('Ibrance', 'palbociclib'))
    assert names_another_trial(RYBELSUS_POOL, None, RYBELSUS_PLUS, ('Rybelsus', 'semaglutide'))
    assert names_another_trial(RYBELSUS_POOL, None, RYBELSUS_SUBCUTANEOUS, ('Rybelsus', 'semaglutide'))


def test_the_brand_in_capitals_keeps_the_pool():
    units = [
        _unit(IBRANCE, 6, f'4.8 Undesirable effects Summary of the safety profile {IBRANCE_POOL} {IBRANCE_FEBRILE}.')
    ]
    scopes = _scopes(
        units,
        {units[0].unit_key: [_statement(IBRANCE_POOL, 'palbociclib in combination with endocrine therapy', 'section')]},
    )
    contexts = pl.DataFrame([_context(IBRANCE, 6, 'Febrile neutropenia', IBRANCE_FEBRILE)], schema=CONTEXTS)
    products = pl.DataFrame({'emaProductNumber': [IBRANCE], 'medicineName': ['Ibrance'], 'inn': ['palbociclib']})
    with_names = carry_scopes(contexts, scopes, units_frame(units), products)
    without = carry_scopes(contexts, scopes, units_frame(units))
    assert with_names['sectionText'].to_list() == ['palbociclib in combination with endocrine therapy']
    assert without['sectionText'].to_list() == [None]
