import pytest

from pts.transformers.clinical_mira.side_effects.regimens import canonical_partner, type_regimen


@pytest.mark.parametrize(
    ('text', 'expected'),
    [
        (None, ('unstated', [])),
        ('monotherapy', ('alone', [])),
        ('pembrolizumab monotherapy', ('alone', [])),
        ('in combination with axitinib', ('combination', ['axitinib'])),
        ('in combination with letrozole or fulvestrant', ('combination', ['fulvestrant', 'letrozole'])),
        ('with dexamethasone', ('combination', ['dexamethasone'])),
        ('placebo', ('comparator', [])),
        ('comparator: methotrexate alone', ('comparator', [])),
        ('pooled safety analysis', ('pooled', [])),
        ('followed by allogeneic HSCT', ('sequence', [])),
        (
            'nivolumab 240 mg every 2 weeks in combination with cabozantinib 40 mg once daily',
            ('combination', ['cabozantinib']),
        ),
        ('in combination with enfortumab vedotin', ('combination', ['enfortumab vedotin'])),
    ],
)
def test_type_regimen(text, expected):
    assert type_regimen(text, ['pembrolizumab']) == expected


def test_own_substance_is_not_a_partner():
    assert type_regimen('palbociclib plus letrozole', ['palbociclib']) == ('combination', ['letrozole'])


def test_own_substance_compared_case_insensitively():
    assert type_regimen('Palbociclib plus Letrozole', ['PALBOCICLIB']) == ('combination', ['letrozole'])


@pytest.mark.parametrize(
    'text',
    [
        'with chemotherapy, RT or CRT',
        'when added to metformin alone',
        'patients with imatinib-resistant or intolerant CML in chronic phase',
        'Polivy plus R-CHP arm',
    ],
)
def test_undecided_wording_returns_none(text):
    assert type_regimen(text, ['pembrolizumab']) is None


def test_canonical_partner():
    assert canonical_partner('Cabozantinib 40 mg once daily (N=12) arm') == 'cabozantinib'


def test_treated_with_own_substance_is_not_a_combination():
    assert type_regimen('patients treated with atazanavir', ['atazanavir']) is None


@pytest.mark.parametrize(
    ('text', 'expected'),
    [
        ('With dexamethasone', ('combination', ['dexamethasone'])),
        ('Combination with axitinib', ('combination', ['axitinib'])),
        ('Plus letrozole', ('combination', ['letrozole'])),
        ('patients receiving pembrolizumab in combination with axitinib', ('combination', ['axitinib'])),
        ('patients receiving pembrolizumab', ('pooled', [])),
        ('tofacitinib 5 mg twice daily', ('alone', [])),
        ('ticagrelor', ('alone', [])),
    ],
)
def test_case_receiving_and_own_substance(text, expected):
    assert type_regimen(text, ['pembrolizumab', 'tofacitinib', 'ticagrelor']) == expected


@pytest.mark.parametrize('text', ['with food', 'With a meal', 'with alcohol', 'with low dose'])
def test_non_drug_partner_returns_none(text):
    assert type_regimen(text, ['pembrolizumab']) is None
