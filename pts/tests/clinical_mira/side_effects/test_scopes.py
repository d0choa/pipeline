import json

import polars as pl
import pytest

from pts.transformers.clinical_mira.side_effects.layers import units_frame
from pts.transformers.clinical_mira.side_effects.scopes import (
    LEVELS,
    SCOPES_SCHEMA,
    carry_scopes,
    label_defaults,
    scopes_frame,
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

    assert scopes.select('appliesTo', 'text', 'treatment', 'position').rows() == [
        ('following text', OPDIVO_MONO, 'Nivolumab as monotherapy', 0),
        ('table5', SPRYCEL_INTRO, None, ' '.join(SPRYCEL_P13.lower().split()).index('the following')),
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
    after = {OPDIVO_UNITS[2].unit_key: [_statement(OPDIVO_AFTER_18, 'nivolumab alone', 'Table 18')]}
    headache = [_context(OPDIVO, 27, 'Headache', 'Very common headache', table='Table 18')]
    assert _carried(headache, OPDIVO_UNITS, _scopes(OPDIVO_UNITS, after))['Headache']['captionText'] == (
        'nivolumab alone'
    )

    before = {OPDIVO_UNITS[0].unit_key: [_statement(OPDIVO_TABLE_18, 'nivolumab monotherapy', 'Table 18')]}
    carried = _carried(headache, OPDIVO_UNITS, _scopes(OPDIVO_UNITS, after | before))
    assert carried['Headache']['captionText'] == 'nivolumab monotherapy'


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
