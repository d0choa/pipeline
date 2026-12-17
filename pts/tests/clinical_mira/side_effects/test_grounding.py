from pts.transformers.clinical_mira.side_effects.grounding import (
    _holds,
    ground,
    normalise,
    quote_from_page,
    widen_quote,
)

PAGE = 'Adverse reactions. Very common: nausea, vomiting, diarrhoea. Common: dizziness'


def test_ground_ok():
    assert ground('Nausea', 'Very common: nausea, vomiting', PAGE) == (None, False)


def test_ground_no_quote():
    assert ground('Nausea', None, PAGE) == ('no_quote', False)
    assert ground('Nausea', '  ', PAGE) == ('no_quote', False)


def test_ground_quote_not_on_page():
    assert ground('Nausea', 'nausea was frequent', PAGE) == ('quote_not_on_page', False)


def test_ground_event_not_in_quote():
    assert ground('Headache', 'Very common: nausea, vomiting', PAGE) == ('event_not_in_quote', False)


def test_ground_normalises_typography():
    page = 'Patient\u2019s \ufb02ushing and hyper- tension'
    assert ground('flushing', "Patient's flushing and hypertension", page) == (None, False)


def test_ground_hyphen_and_space_variants():
    page = 'an anti- inflammatory effect'
    assert ground('inflammatory', 'anti-inflammatory effect', page) == (None, False)
    assert ground('inflammatory', 'anti-inflammation effect', page) == ('quote_not_on_page', False)


def test_ground_event_words_in_quote():
    assert ground('Vomiting and nausea', 'Very common: nausea, vomiting', PAGE) == (None, False)
    assert ground('Pain in the back', 'Common: dizziness', PAGE) == ('event_not_in_quote', False)


def test_ground_short_event_needs_whole_match():
    assert ground('flu', 'Common: dizziness', PAGE) == ('event_not_in_quote', False)


def test_normalise():
    assert normalise('A\u00adB  \u201cC\u201d\n\u2018d\u2019 hyper-\ntension') == 'ab "c" \'d\' hypertension'


def test_ground_quote_stitched_from_table_cells():
    page = 'Nervous system disorders Bradykinesia Dizziness. Frequency Common Uncommon'
    assert ground('Bradykinesia', 'Common Bradykinesia', page) == (None, False)


def test_ground_quote_with_a_word_off_the_page():
    page = 'Nervous system disorders Bradykinesia Dizziness. Frequency Common Uncommon'
    assert ground('Bradykinesia', 'Common Bradykinesia severe', page) == ('quote_not_on_page', False)


def test_ground_word_split_in_a_table_cell():
    page = 'Investigations gamma-glutamyltransf erase increased Frequency Very common'
    quote = 'Very common gamma-glutamyltransferase increased'
    assert ground('Gamma-glutamyltransferase increased', quote, page) == (None, False)


def test_ground_word_absent_even_squashed():
    page = 'Investigations gamma-glutamyltransf erase increased Frequency Very common'
    quote = 'Very common gamma-glutamyltransferase decreased'
    assert ground('Gamma-glutamyltransferase', quote, page) == ('quote_not_on_page', False)


def test_ground_uses_alt_text_for_cells_split_across_lines():
    interleaved = 'skin, Pruritus, Hyperbilirubinaemi Skin Photosensitivity a reaction'
    in_order = 'Pruritus Hyperbilirubinaemi\r\na Photosensitivity reaction'
    assert ground('Hyperbilirubinaemia', 'Hyperbilirubinaemia', interleaved, alt_text=in_order) == (None, False)


def test_ground_quote_on_context_page():
    assert ground('Fatigue', 'Fatigue', 'Nausea', context_text='Fatigue very common') == (None, True)
    assert ground('Fatigue', 'Fatigue', 'Fatigue', context_text='Fatigue very common') == (None, False)


def test_ground_event_via_page_defined_abbreviation():
    page = 'Cytokine release syndrome (CRS) occurred in 93% of patients. CRS was grade 3 in 13%.'
    assert ground('Cytokine release syndrome', 'CRS was grade 3 in 13%', page)[0] is None
    assert ground('CRS', 'Cytokine release syndrome (CRS) occurred in 93% of patients', page)[0] is None
    assert ground('Neutropenia', 'CRS was grade 3 in 13%', page)[0] == 'event_not_in_quote'


def test_ground_abbreviation_defined_after_other_words():
    page = 'In patients treated, cytokine release syndrome (CRS) occurred in 93%. CRS was grade 3 in 13%.'
    assert ground('Cytokine release syndrome', 'CRS was grade 3 in 13%', page)[0] is None


def test_ground_event_via_term_canonical():
    page = 'increase in blood urea was common'
    assert ground('Blood urea increased', 'increase in blood urea', page)[0] is None
    assert ground('Brain oedema', 'cerebral oedema', 'cerebral oedema', term_canonical='Cerebral oedema')[0] is None
    assert ground('Brain oedema', 'cerebral oedema', 'cerebral oedema')[0] == 'event_not_in_quote'


def test_ground_marker_on_event_only():
    assert ground('Acute myeloid leukaemia1', 'Acute myeloid leukaemia', 'Acute myeloid leukaemia')[0] is None


def test_ground_abbreviation_name_with_a_hyphen():
    page = 'Cases of Stevens-Johnson syndrome (SJS) were reported. SJS was fatal in one case.'
    assert ground('Stevens-Johnson syndrome', 'SJS was fatal in one case', page)[0] is None
    assert ground('Syndrome', 'SJS was fatal in one case', page)[0] == 'event_not_in_quote'


def test_ground_capitalised_word_in_brackets_is_no_abbreviation():
    page = 'Skin disorders. Rash (Common) and pruritus. Common: dizziness'
    assert ground('Rash', 'Common: dizziness', page)[0] == 'event_not_in_quote'


def test_ground_abbreviation_with_fewer_words_than_capitals():
    page = 'Increased alanine aminotransferase (ALT) was reported. ALT increased in 5%.'
    assert ground('Alanine aminotransferase increased', 'ALT increased in 5%', page)[0] is None
    assert ground('Aminotransferase increased', 'ALT increased in 5%', page)[0] == 'event_not_in_quote'


def test_ground_known_abbreviation_needs_capitals_in_the_quote():
    page = 'Rash occurred in ten patients. TEN occurred rarely.'
    assert ground('Toxic epidermal necrolysis', 'Rash occurred in ten patients.', page)[0] == 'event_not_in_quote'
    assert ground('Toxic epidermal necrolysis', 'TEN occurred rarely.', page)[0] is None


def test_ground_abbreviation_defined_on_the_alt_text():
    interleaved = 'Investigations Creatine (CPK) phosphokinase. CPK increased in 5%.'
    in_order = 'Investigations\r\nCreatine phosphokinase (CPK)\r\nCPK increased in 5%.'
    quote = 'CPK increased in 5%'
    assert ground('Creatine phosphokinase', quote, interleaved)[0] == 'event_not_in_quote'
    assert ground('Creatine phosphokinase', quote, interleaved, alt_text=in_order)[0] is None


# Excerpts from the plan 2b sample's pdfium text (Filgrastim EMEA/H/C/000918, Capecitabine EMEA/H/C/002568,
# Yescarta EMEA/H/C/004480). The alt text carries the soft hyphen as U+0002; pdfium's own mark is U+FFFE.
FILGRASTIM_P13 = 'Blood and \r\nlymphatic \r\nsystem \r\ndisorders\r\nThrombocyto\x02penia\r\nAnaemiae\r\n'
FILGRASTIM_P13_TEXT = 'Blood and Thrombocyto- Splenomegalya Leukocytosisa Splenic rupturea lymphatic penia Haemoglobin'
FILGRASTIM_P14 = 'Hepatomegaly\r\nBlood alkaline \r\nphosphatase \r\nAspartate ami\x02notransferase \r\nincreased\r\n'
FILGRASTIM_P14_TEXT = 'Constipatione Nauseaa Hepatobiliary Hepatomegaly Aspartate ami- disorders Blood notransferase'
FILGRASTIM_P14_PAIR = (FILGRASTIM_P14_TEXT, FILGRASTIM_P14)
CAPECITABINE_P15_ALT = (
    'Rash, Alopecia, \r\nErythema, Dry \r\nskin, Pruritus, Skin \r\nhyper\x02pigmentation, Rash \r\nmacular, Skin \r\n'
    'desquamation, \r\nDermatitis, \r\nPigmentation \r\ndisorder, Nail \r\ndisorder\r\n'
)
CAPECITABINE_P15_TEXT = (
    'erythematosus tissue ia syndrome** skin, Pruritus, Skin Photosensitivity (rare), Severe skin disorders hyper- '
    'reaction, Palmar reactions such as pigmentation, Rash erythema, Swelling Stevens-Johnson macular, Skin face'
)
CAPECITABINE_SKIN_CELL = (
    'Rash, Alopecia, Erythema, Dry skin, Pruritus, Skin hyperpigmentation, Rash macular, Skin desquamation, '
    'Dermatitis, Pigmentation disorder, Nail disorder'
)
YESCARTA_P14 = (
    'Description of selected adverse reactions Cytokine release syndrome In ZUMA-1 and ZUMA-7, CRS occurred in 92% of '
    'patients. Eight percent (8%) of patients experienced Grade 3 or higher'
)


def test_normalise_soft_hyphen_marks():
    assert normalise('Thrombocyto\ufffepenia') == 'thrombocytopenia'
    assert normalise('Thrombocyto\x02penia') == 'thrombocytopenia'
    assert normalise('Rash\npruritus') == 'rash pruritus'


def test_ground_pdfium_soft_hyphen():
    for event, quote, text, alt in [
        ('Thrombocytopenia', 'Thrombocytopenia', FILGRASTIM_P13_TEXT, FILGRASTIM_P13),
        ('Aspartate aminotransferase increased', 'Aspartate aminotransferase increased', *FILGRASTIM_P14_PAIR),
    ]:
        assert ground(event, quote, text, alt_text=alt) == (None, False)


def test_ground_capecitabine_skin_cell():
    page = CAPECITABINE_P15_TEXT
    for event in ('Skin hyperpigmentation', 'Rash macular', 'Nail disorder'):
        assert ground(event, CAPECITABINE_SKIN_CELL, page, alt_text=CAPECITABINE_P15_ALT) == (None, False)


def test_ground_glued_footnote_letter():
    # the page word is the quote word plus its footnote letter; a different letter is not tolerated
    assert ground('Constipation', 'Constipation', FILGRASTIM_P14_TEXT) == (None, False)
    assert ground('Constipation', 'Constipationc', FILGRASTIM_P14_TEXT) == ('quote_not_on_page', False)


def test_ground_known_abbreviation():
    quote = 'In ZUMA-1 and ZUMA-7, CRS occurred in 92% of patients.'
    assert ground('Cytokine release syndrome', quote, YESCARTA_P14) == (None, False)
    assert ground('Cytokine Release Syndrome', quote, YESCARTA_P14) == (None, False)
    assert ground('Cerebral oedema', quote, YESCARTA_P14) == ('event_not_in_quote', False)


FOOTNOTE_PAGE = (
    'Haemorrhages\nPetechiae, epistaxis\nª Haemorrhages includes contusion, haematoma,\n'
    'haemorrhage intracranial and purpura.'
)


def test_quote_from_page_finds_footnote_line():
    assert quote_from_page('Purpura', 'Haemorrhages', FOOTNOTE_PAGE) == ('haemorrhage intracranial and purpura.', False)


def test_quote_from_page_from_context_page():
    assert quote_from_page('Purpura', 'Haemorrhages', 'Unrelated text.', context_text=FOOTNOTE_PAGE) == (
        'haemorrhage intracranial and purpura.',
        True,
    )


def test_page_quote_needs_parent_on_page():
    assert quote_from_page('Purpura', 'Thrombocytopenia', FOOTNOTE_PAGE) is None


def test_quote_from_page_none_when_term_absent():
    assert quote_from_page('Ecchymosis', 'Haemorrhages', FOOTNOTE_PAGE) is None


def test_quote_from_page_cuts_a_long_line_at_sentences():
    table = ' '.join(f'Row{i} Common Infusion related reaction' for i in range(25))
    footnote = 'g. Encephalopathy includes agraphia, aphasia, confusional state, stupor, toxic encephalopathy h.'
    text = f'{table} {footnote} Tremor includes tremor, head titubation'
    assert '\n' not in text and len(text) > 700
    found = quote_from_page('stupor', 'Encephalopathy', text)
    assert found is not None
    quote, from_context = found
    assert 'Encephalopathy includes' in quote and 'stupor' in quote and len(quote) <= 600
    assert not from_context


def test_quote_from_page_prefers_segment_naming_parent():
    text = 'Stupor was seen in some patients.\nHaemorrhages includes stupor and purpura.'
    assert quote_from_page('Stupor', 'Haemorrhages', text) == ('Haemorrhages includes stupor and purpura.', False)


def test_quote_from_page_joins_adjacent_segments():
    text = 'Haemorrhages includes contusion,\nhaematoma and purpura.'
    assert quote_from_page('Contusion haematoma', 'Haemorrhages', text) == (
        'Haemorrhages includes contusion, haematoma and purpura.',
        False,
    )


def test_quote_from_page_searches_alt_text():
    found = quote_from_page('Purpura', 'Haemorrhages', 'Unrelated.', alt_text=FOOTNOTE_PAGE)
    assert found == ('haemorrhage intracranial and purpura.', False)


def test_quote_from_page_needs_every_word_of_the_term():
    assert quote_from_page('AST increased', 'Hepatotoxicity', 'Hepatotoxicity includes ALT increased.') is None
    assert quote_from_page('Flu', 'Reactions', 'Reactions include Fluid retention.') is None
    assert quote_from_page('Hives', 'Reactions', 'Reactions include Archives of data.') is None


def test_ground_dotted_v7_quote():
    assert ground('Purpura', 'Haemorrhages includes ... purpura', FOOTNOTE_PAGE) == (None, False)


def test_quote_from_page_finds_plural_term():
    found = quote_from_page('Contusions', 'Haemorrhages', 'Haemorrhages includes contusion and purpura.')
    assert found == ('Haemorrhages includes contusion and purpura.', False)


KEYTRUDA_PNEUMONITIS = (
    'In patients with NSCLC, pneumonitis occurred in 230 (6.1%), including Grade 2, 3, 4 or 5 cases in\n'
    '103 (2.7%), 63 (1.7%), 17 (0.4%) and 10 (0.3%), respectively. In patients with locally advanced or\n'
    'metastatic NSCLC, pneumonitis occurred in 8.9% with a history of prior thoracic radiation. In patients\n'
    'with cHL, the incidence of pneumonitis (all Grades) ranged from 5.2% to 10.8% for cHL patients in\n'
    'KEYNOTE-087 (n=210) and KEYNOTE-204 (n=148), respectively.'
)
KEYTRUDA_CHL = (
    'In patients with cHL, the incidence of pneumonitis (all Grades) ranged from 5.2% to 10.8% for cHL patients in '
    'KEYNOTE-087 (n=210) and KEYNOTE-204 (n=148), respectively.'
)
CHL_QUOTE = 'ranged from 5.2% to 10.8% for cHL patients in KEYNOTE-087 (n=210) and KEYNOTE-204 (n=148)'
IBRANCE_TABLE = (
    'General disorders and administration site conditions\nVery common\n'
    'Fatigue 362 (41.5) 23 (2.6) 2 (0.2)\nAsthenia 118 (13.5) 14 (1.6) 1 (0.1)\nPyrexia 115 (13.2) 1 (0.1) 0 (0.0)\n'
    'Investigations\nVery common\nALT increased 92 (10.6) 18 (2.1) 1 (0.1)'
)


def test_widen_to_sentence():
    assert ground('Pneumonitis', CHL_QUOTE, KEYTRUDA_PNEUMONITIS) == ('event_not_in_quote', False)
    assert widen_quote('Pneumonitis', CHL_QUOTE, KEYTRUDA_PNEUMONITIS) == (KEYTRUDA_CHL, False)


def test_widen_to_table_row():
    found = widen_quote('ALT increased', '92 (10.6) 18 (2.1) 1 (0.1)', IBRANCE_TABLE)
    assert found == ('ALT increased 92 (10.6) 18 (2.1) 1 (0.1)', False)


def test_widen_never_crosses_sentence():
    page = '103 (2.7%), 63 (1.7%), 17 (0.4%) and 10 (0.3%), respectively. Colitis occurred in 158 (2.1%) patients.'
    assert widen_quote('Colitis', '17 (0.4%) and 10 (0.3%), respectively', page) is None


def test_widen_tries_every_occurrence():
    assert widen_quote('Pyrexia', '1 (0.1)', IBRANCE_TABLE) == ('Pyrexia 115 (13.2) 1 (0.1) 0 (0.0)', False)


def test_widen_none_when_quote_not_on_page():
    assert widen_quote('Pneumonitis', 'occurred in 324 (4.2%) patients', KEYTRUDA_PNEUMONITIS) is None


def test_widen_on_context_page_flags_it():
    found = widen_quote(
        'Pneumonitis', CHL_QUOTE, 'Colitis occurred in 158 (2.1%) patients.', context_text=KEYTRUDA_PNEUMONITIS
    )
    assert found == (KEYTRUDA_CHL, True)


def test_widen_respects_max_length():
    cases = ', '.join(['143 (1.9%), 81 (1.1%), 19 (0.2%) and 9 (0.1%) patients'] * 12)
    page = f'Pneumonitis occurred in 324 (4.2%) patients, including Grade 2, 3, 4 or 5 cases in {cases}, respectively.'
    assert '\n' not in page and len(page) > 600
    assert widen_quote('Pneumonitis', '19 (0.2%) and 9 (0.1%) patients', page) is None


def test_widen_refuses_a_row_without_the_quote():
    assert widen_quote('Fatigue', '1 (0.1)', IBRANCE_TABLE) is None


def test_widen_never_joins_table_rows():
    assert widen_quote('Fatigue', '14 (1.6)', IBRANCE_TABLE) is None
    assert widen_quote('Pyrexia', '118 (13.5)', IBRANCE_TABLE) is None


def test_widen_prefers_the_sentence_to_a_line_cut_mid_sentence():
    page = (
        'Immune-mediated colitis\n'
        'Colitis occurred in 158 (2.1%) patients, including Grade 2, 3 or 4 cases in 49 (0.6%), 82 (1.1%) and\n'
        '6 (0.1%) patients, respectively, receiving pembrolizumab. The median time to onset of colitis was\n'
        '4.3 months (range: 2 days to 24.3 months).'
    )
    sentence = (
        'Colitis occurred in 158 (2.1%) patients, including Grade 2, 3 or 4 cases in 49 (0.6%), 82 (1.1%) and '
        '6 (0.1%) patients, respectively, receiving pembrolizumab.'
    )
    assert widen_quote('Colitis', 'including Grade 2, 3 or 4 cases in 49 (0.6%)', page) == (sentence, False)


def test_widen_joins_a_hyphenated_line_without_a_space():
    page = 'In patients with cHL, the incidence of pneumonitis (all Grades) was 5.2% for immune-\nmediated cases.'
    assert widen_quote('Pneumonitis', 'was 5.2% for immune-mediated cases', page) == (
        'In patients with cHL, the incidence of pneumonitis (all Grades) was 5.2% for immune-mediated cases.',
        False,
    )


KEYTRUDA_COLITIS = (
    'Immune-mediated colitis Colitis occurred in 158 (2.1%) patients, including Grade 2, 3 or 4 cases in 49 (0.6%), '
    '82 (1.1%) and 6 (0.1%) patients, respectively, receiving pembrolizumab. The median time to onset of colitis was '
    '4.3 months (range: 2 days to 24.3 months). In patients with CRC treated with pembrolizumab as monotherapy '
    '(n=153), the incidence of colitis was 6.5% (all Grades) with 2.0% Grade 3 and 1.3% Grade 4.'
)


def test_widen_needs_the_quote_as_one_run_of_words():
    """Keytruda p22: every word of the quote is in the first colitis sentence, but not in that order."""
    crc = (
        'In patients with CRC treated with pembrolizumab as monotherapy (n=153), the incidence of colitis was 6.5% '
        '(all Grades) with 2.0% Grade 3 and 1.3% Grade 4.'
    )
    assert widen_quote('Colitis', '2.0% Grade 3 and 1.3% Grade 4', KEYTRUDA_COLITIS) == (crc, False)


def test_widen_keytruda_respectively_counts_only_to_their_sentence():
    """Keytruda p22: "10 (0.3%), respectively" widens to the NSCLC sentence that holds it, never the cHL one."""
    found = widen_quote('Pneumonitis', '10 (0.3%), respectively', KEYTRUDA_PNEUMONITIS)
    assert found is not None
    assert found[0].startswith('In patients with NSCLC, pneumonitis occurred in 230 (6.1%)')
    assert 'cHL' not in found[0]


IBRANCE_FEBRILE = (
    'Febrile neutropenia has been reported in 0.9% of patients receiving IBRANCEin combination with fulvestrant and '
    'in1.7% ofpatients receiving palbociclib in combination with letrozole.'
)


def test_widen_holds_a_quote_whose_page_text_fuses_words():
    """Ibrance: the PDF text fuses "in1.7% ofpatients"; the quote still holds as one run of squashed text."""
    quote = 'in 1.7% of patients receiving palbociclib in combination with letrozole'
    assert widen_quote('Febrile neutropenia', quote, f'Neutropenia was common. {IBRANCE_FEBRILE}') == (
        IBRANCE_FEBRILE,
        False,
    )


def test_holds_a_squashed_quote_only_on_number_edges():
    """A short numeric quote is not held by a longer number: "10 (0.3%)" in "110 (0.3%)", "1.0%" in "11.0%"."""
    assert not _holds('10 (0.3%), respectively', 'occurred in 110 (0.3%), respectively, of patients')
    assert not _holds('1.0% Grade 3', 'with 11.0% Grade 3 events')
    assert _holds('10 (0.3%), respectively', 'occurred in 10 (0.3%), respectively, of patients')
    assert _holds('in 1.7% of patients receiving palbociclib', IBRANCE_FEBRILE)
