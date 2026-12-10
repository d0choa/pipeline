from pts.transformers.clinical_mira.side_effects.grounding import ground, normalise

PAGE = 'Adverse reactions. Very common: nausea, vomiting, diarrhoea. Common: dizziness'


def test_ground_ok():
    assert ground('Nausea', 'Very common: nausea, vomiting', PAGE) is None


def test_ground_no_quote():
    assert ground('Nausea', None, PAGE) == 'no_quote'
    assert ground('Nausea', '  ', PAGE) == 'no_quote'


def test_ground_quote_not_on_page():
    assert ground('Nausea', 'nausea was frequent', PAGE) == 'quote_not_on_page'


def test_ground_event_not_in_quote():
    assert ground('Headache', 'Very common: nausea, vomiting', PAGE) == 'event_not_in_quote'


def test_ground_normalises_typography():
    page = 'Patient\u2019s \ufb02ushing and hyper- tension'
    assert ground('flushing', "Patient's flushing and hypertension", page) is None


def test_ground_hyphen_and_space_variants():
    page = 'an anti- inflammatory effect'
    assert ground('inflammatory', 'anti-inflammatory effect', page) is None
    assert ground('inflammatory', 'anti-inflammation effect', page) == 'quote_not_on_page'


def test_ground_event_words_in_quote():
    assert ground('Vomiting and nausea', 'Very common: nausea, vomiting', PAGE) is None
    assert ground('Pain in the back', 'Common: dizziness', PAGE) == 'event_not_in_quote'


def test_ground_short_event_needs_whole_match():
    assert ground('flu', 'Common: dizziness', PAGE) == 'event_not_in_quote'


def test_normalise():
    assert normalise('A\u00adB  \u201cC\u201d\n\u2018d\u2019 hyper-\ntension') == 'ab "c" \'d\' hypertension'


def test_ground_quote_stitched_from_table_cells():
    page = 'Nervous system disorders Bradykinesia Dizziness. Frequency Common Uncommon'
    assert ground('Bradykinesia', 'Common Bradykinesia', page) is None


def test_ground_quote_with_a_word_off_the_page():
    page = 'Nervous system disorders Bradykinesia Dizziness. Frequency Common Uncommon'
    assert ground('Bradykinesia', 'Common Bradykinesia severe', page) == 'quote_not_on_page'


def test_ground_word_split_in_a_table_cell():
    page = 'Investigations gamma-glutamyltransf erase increased Frequency Very common'
    quote = 'Very common gamma-glutamyltransferase increased'
    assert ground('Gamma-glutamyltransferase increased', quote, page) is None


def test_ground_word_absent_even_squashed():
    page = 'Investigations gamma-glutamyltransf erase increased Frequency Very common'
    quote = 'Very common gamma-glutamyltransferase decreased'
    assert ground('Gamma-glutamyltransferase', quote, page) == 'quote_not_on_page'
