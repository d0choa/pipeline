from pts.transformers.clinical_mira.side_effects.grounding import ground, normalise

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


def test_ground_abbreviation_defined_on_the_alt_text():
    interleaved = 'Investigations Alanine (ALT) aminotransferase. ALT increased in 5%.'
    in_order = 'Investigations\r\nAlanine aminotransferase (ALT)\r\nALT increased in 5%.'
    quote = 'ALT increased in 5%'
    assert ground('Alanine aminotransferase', quote, interleaved)[0] == 'event_not_in_quote'
    assert ground('Alanine aminotransferase', quote, interleaved, alt_text=in_order)[0] is None
