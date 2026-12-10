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
    page = 'Patient\u2019s \ufb02ushing and hyper-\ntension'
    assert ground('flushing', "Patient's flushing and hypertension", page) is None


def test_ground_event_words_in_quote():
    assert ground('Vomiting and nausea', 'Very common: nausea, vomiting', PAGE) is None
    assert ground('Pain in the back', 'Common: dizziness', PAGE) == 'event_not_in_quote'


def test_ground_short_event_needs_whole_match():
    assert ground('flu', 'Common: dizziness', PAGE) == 'event_not_in_quote'


def test_normalise():
    assert normalise('A\u00adB  \u201cC\u201d\n\u2018d\u2019 hyper-\ntension') == 'ab "c" \'d\' hypertension'
