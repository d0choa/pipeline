"""The Part C sample manifest and the checks' wait set and scope packets."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

import polars as pl
import pytest

HERE = Path(__file__).resolve().parent


def _load(name: str, path: Path):
    """The module at ``path``, by path: ``checks`` is also partA's and partB's module name."""
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


manifest_module = _load('partC_sample_manifest', HERE / 'sample_manifest.py')
checks = _load('partC_checks', HERE / 'checks.py')


def _row(number: str, name: str, **extra: Any) -> dict[str, Any]:
    return {
        'emaProductNumber': number,
        'medicineName': name,
        'pdfPath': f'input/ema/pdf/{number.replace("/", "_")}.pdf',
        'status': 'downloaded',
        **extra,
    }


def _manifest() -> list[dict[str, Any]]:
    numbers = dict(manifest_module.LISTED.items())
    numbers |= {
        'EMEA/H/C/006279': 'Kyinsu',
        'EMEA/H/C/001114': 'Onbrez Breezhaler',
        'EMEA/H/C/002679': 'Ultibro Breezhaler',
        'EMEA/H/C/004806': 'Takhzyro',
        'EMEA/H/C/004320': 'Hyrimoz',
        'EMEA/H/C/006516': 'Ubeslo',
    }
    return [_row(number, name, medicineStatus='Authorised') for number, name in numbers.items()]


def test_sample_c_includes_listed_and_sample100() -> None:
    manifest = _manifest()
    sample100 = [
        _row('EMEA/H/C/004320', 'Hyrimoz', sampleStratum='2010-2018|biosimilar'),
        _row('EMEA/H/C/004480', 'Yescarta', sampleStratum='2010-2018|advanced_therapy'),
    ]

    rows = manifest_module.sample_c(manifest, sample100)

    numbers = [row['emaProductNumber'] for row in rows]
    assert len(numbers) == len(set(numbers))
    # the sample's rows first, in its order; Yescarta (listed too) is not repeated
    assert numbers[:2] == ['EMEA/H/C/004320', 'EMEA/H/C/004480']
    assert set(numbers) == {'EMEA/H/C/004320'} | set(manifest_module.LISTED) | {
        'EMEA/H/C/006279',
        'EMEA/H/C/001114',
        'EMEA/H/C/002679',
    }
    assert 'EMEA/H/C/004806' not in numbers
    # every row is the manifest's (current columns), the sample's stratum kept
    by_number = {row['emaProductNumber']: row for row in rows}
    assert by_number['EMEA/H/C/004320']['medicineStatus'] == 'Authorised'
    assert by_number['EMEA/H/C/004320']['sampleStratum'] == '2010-2018|biosimilar'
    assert by_number['EMEA/H/C/006279']['sampleStratum'] == manifest_module.LISTED_STRATUM
    for number in ('EMEA/H/C/000249', 'EMEA/H/C/006302', 'EMEA/H/C/005865', 'EMEA/H/C/003728', 'EMEA/H/C/006426'):
        assert number in by_number
    for gold in manifest_module.GOLD:
        assert gold in by_number


def test_sample_c_fails_on_unknown_number() -> None:
    manifest = [row for row in _manifest() if row['emaProductNumber'] != 'EMEA/H/C/000249']

    with pytest.raises(ValueError, match='EMEA/H/C/000249'):
        manifest_module.sample_c(manifest, [])
    with pytest.raises(ValueError, match='EMEA/H/C/009999'):
        manifest_module.sample_c(_manifest(), [_row('EMEA/H/C/009999', 'Unknown')])


def test_sample_c_fails_on_unknown_name() -> None:
    manifest = [row for row in _manifest() if row['medicineName'] != 'Kyinsu']

    with pytest.raises(ValueError, match='Kyinsu'):
        manifest_module.sample_c(manifest, [])


# ---------------------------------------------------------------------------------------------------------------------
# the Part A rows that wait for table structure

CAPECITABINE, ULTIBRO = 'EMEA/H/C/002386', 'EMEA/H/C/002679'
_CONTEXT = {
    'smpcId': 'smpc',
    'assertion': 'present',
    'eventRole': 'reaction',
    'parentEvent': None,
    'source': 'clinical_trial',
    'frequencyPercent': None,
    'frequencyPrefix': None,
    'frequencyUnit': None,
    'frequencyWord': None,
    'severity': None,
    'dose': None,
    'doseUnit': None,
    'patientPopulation': None,
    'evidenceQuote': None,
    'agreement': 1.0,
    'eventAgreement': 1.0,
    'regimenPartners': [],
    'isMainRegimen': False,
    'severityScope': 'all',
    'isSubset': False,
    'isComparator': False,
    'populationKey': None,
    'treatmentKey': None,
}


def _context(number: str, event: str, page: int, table: str | None, regimen: str, **extra: Any) -> dict[str, Any]:
    return {
        **_CONTEXT,
        'emaProductNumber': number,
        'adverseEvent': event,
        'termCanonical': event,
        'page': page,
        'tableLocation': table,
        'regimenType': regimen,
        'attribution': 'product',
        'treatmentDescription': None,
        **extra,
    }


def _snapshot(root: Path) -> Path:
    """A Part A snapshot: Capecitabine Accord's combination Table 6 and monotherapy Table 5, and Ultibro."""
    with_docetaxel = 'Capecitabine in combination with docetaxel'
    contexts = [
        # Table 6: capecitabine in combination therapy; alopecia stated unstated beside it
        _context(CAPECITABINE, 'neutropenia', 12, 'Table 6', 'combination', treatmentDescription=with_docetaxel),
        _context(CAPECITABINE, 'neutropenia', 12, 'Table 6', 'combination', frequencyWord='very common'),
        _context(CAPECITABINE, 'alopecia', 12, 'Table 6', 'unstated', frequencyWord='very common'),
        # bandless: nothing to wait for
        _context(CAPECITABINE, 'lacrimation increased', 12, 'Table 6', 'unstated'),
        # a headline already
        _context(CAPECITABINE, 'stomatitis', 12, 'Table 6', 'unstated', frequencyWord='very common'),
        # Table 5: capecitabine monotherapy, an alone block
        _context(CAPECITABINE, 'nausea', 10, 'Table 5', 'unstated', frequencyWord='very common'),
        _context(
            CAPECITABINE,
            'diarrhoea',
            10,
            'Table 5',
            'alone',
            frequencyWord='very common',
            treatmentDescription='capecitabine monotherapy',
        ),
        # an unstated context also in an alone block: not all of its own contexts wait
        _context(CAPECITABINE, 'fatigue', 12, 'Table 6', 'unstated', frequencyWord='very common'),
        _context(CAPECITABINE, 'fatigue', 10, 'Table 5', 'unstated', frequencyWord='very common'),
        # a label without drug-alone data
        _context(ULTIBRO, 'cough', 5, 'Table 1', 'combination', treatmentDescription='with glycopyrronium'),
        _context(ULTIBRO, 'nasopharyngitis', 5, 'Table 1', 'unstated', frequencyWord='common'),
    ]
    rows = [
        (CAPECITABINE, 'neutropenia', 'very common'),
        (CAPECITABINE, 'alopecia', None),
        (CAPECITABINE, 'lacrimation increased', None),
        (CAPECITABINE, 'stomatitis', 'very common'),
        (CAPECITABINE, 'nausea', None),
        (CAPECITABINE, 'diarrhoea', 'very common'),
        (CAPECITABINE, 'fatigue', None),
        (ULTIBRO, 'nasopharyngitis', None),
    ]
    summary = pl.DataFrame(
        [
            {
                'emaProductNumber': n,
                'adverseEvent': e,
                'termCanonical': e,
                'attribution': 'product',
                'frequencyCategory': b,
            }
            for n, e, b in rows
        ],
        schema={
            'emaProductNumber': pl.String,
            'adverseEvent': pl.String,
            'termCanonical': pl.String,
            'attribution': pl.String,
            'frequencyCategory': pl.String,
        },
    )
    products = pl.DataFrame({
        'emaProductNumber': [CAPECITABINE, ULTIBRO],
        'medicineName': ['Capecitabine Accord', 'Ultibro Breezhaler'],
        'hasDrugAloneData': [True, False],
    })
    snap = root / 'snap'
    frames = {
        'contexts': pl.DataFrame(contexts, infer_schema_length=None),
        'summary': summary.slice(0, 6),
        'rejected': summary.slice(6),
        'products': products,
    }
    for name, frame in frames.items():
        (snap / name).mkdir(parents=True)
        frame.write_parquet(snap / name / 'data.parquet')
    return snap


def test_headline_wait_set(tmp_path: Path) -> None:
    waiting = checks.headline_wait_set(_snapshot(tmp_path))

    # alopecia only: a stated band, null headline, own unstated contexts all in a combination block, drug-alone
    # label. The judge's rejected rows count too (fatigue is rejected, but half its contexts sit in an alone block).
    assert waiting.select('emaProductNumber', 'adverseEvent').rows() == [(CAPECITABINE, 'alopecia')]
    assert 'eventKey' in waiting.columns


# ---------------------------------------------------------------------------------------------------------------------
# scope packets

KALYDECO = 'EMEA/H/C/002494'


def _scoped(n_scoped: int, n_unstated: int) -> pl.DataFrame:
    levels = ['caption', 'heading', 'section', 'main_regimen', 'footnote', 'column']
    rows: list[dict[str, Any]] = [
        {
            'emaProductNumber': KALYDECO,
            'adverseEvent': f'event {i}',
            'page': 13,
            'regimenType': 'alone',
            'scopedTreatment': 'ivacaftor monotherapy',
            'treatmentFrom': levels[i % len(levels)],
            'source': 'clinical_trial',
            'sourceFrom': 'caption',
            'captionText': 'Table 4: Adverse drug reactions in patients treated with ivacaftor',
        }
        for i in range(n_scoped)
    ]
    rows += [
        {
            'emaProductNumber': KALYDECO,
            'adverseEvent': f'unstated {i}',
            'page': 14,
            'regimenType': 'unstated',
            'scopedTreatment': None,
            'treatmentFrom': None,
            'source': 'unspecified',
            'sourceFrom': None,
            'captionText': None,
        }
        for i in range(n_unstated)
    ]
    # a row-stated context is never drawn
    rows.append({**rows[0], 'adverseEvent': 'row stated', 'treatmentFrom': 'row'})
    return pl.DataFrame(rows)


def test_scope_packets_seeded() -> None:
    contexts = _scoped(60, 15)

    first = checks.scope_packet(contexts, KALYDECO)
    again = checks.scope_packet(contexts, KALYDECO)

    assert first.equals(again)
    assert first.height == 50
    drawn = first.filter(pl.col('drawn') == 'scope')
    assert drawn.height == 40
    assert drawn['treatmentFrom'].is_in(['row']).not_().all()
    assert drawn['treatmentFrom'].is_not_null().all()
    assert first.filter(pl.col('drawn') == 'unstated')['regimenType'].eq('unstated').all()
    assert {'adverseEvent', 'page', 'scopedTreatment', 'treatmentFrom', 'source', 'sourceFrom', 'scopeText'} <= set(
        first.columns
    )
    assert drawn['scopeText'].is_not_null().all()
    # another seed draws other contexts; a small label gives what it has
    assert not drawn.equals(checks.scope_packet(contexts, KALYDECO, seed=1).filter(pl.col('drawn') == 'scope'))
    assert checks.scope_packet(_scoped(5, 2), KALYDECO).height == 7


# ---------------------------------------------------------------------------------------------------------------------
# the Kalydeco dagger rows: no drug-alone headline, a combination-scoped band

_ENTRY = pl.Struct({'frequencyCategory': pl.String, 'regimenType': pl.String})


def _influenza(attribution: str, band: str | None, regimen: str | None, entries: list[tuple[str, str]]) -> pl.DataFrame:
    return pl.DataFrame(
        {
            'attribution': [attribution],
            'frequencyCategory': [band],
            'frequencyCategoryRegimen': [regimen],
            'frequencyByPopulation': [[{'frequencyCategory': b, 'regimenType': r} for b, r in entries]],
        },
        schema={
            'attribution': pl.String,
            'frequencyCategory': pl.String,
            'frequencyCategoryRegimen': pl.String,
            'frequencyByPopulation': pl.List(_ENTRY),
        },
    )


def test_combination_scoped_check() -> None:
    with_elx = 'with elexacaftor and tezacaftor'
    scoped = checks.combination_scoped
    # a combination row, common
    assert scoped(_influenza('combination', 'common', with_elx, [('common', 'combination')]), 'common')
    # a product row with no headline and a scoped combination entry
    assert scoped(_influenza('product', None, None, [('common', 'combination')]), 'common')
    # a product row whose headline is the combination's, scoped
    assert scoped(_influenza('product', 'common', with_elx, [('common', 'combination')]), 'common')
    # Part B's state: product, no headline, only an unstated entry
    assert not scoped(_influenza('product', None, None, [('common', 'unstated')]), 'common')
    # a drug-alone (unscoped) headline fails even beside a scoped entry
    assert not scoped(_influenza('product', 'common', None, [('common', 'combination')]), 'common')
    # another band
    assert not scoped(_influenza('combination', 'uncommon', with_elx, [('uncommon', 'combination')]), 'common')


# ---------------------------------------------------------------------------------------------------------------------
# leak draw


def test_leak_draw_renders_rows(tmp_path: Path) -> None:
    n = 5
    waiting = pl.DataFrame({
        'emaProductNumber': [CAPECITABINE] * n,
        'eventKey': [f'event{i}' for i in range(n)],
        'adverseEvent': [f'event {i}' for i in range(n)],
    })
    rows = pl.DataFrame({
        'emaProductNumber': [CAPECITABINE] * n,
        'eventKey': [f'event{i}' for i in range(n)],
        'adverseEvent': [f'event {i}' for i in range(n)],
        'attribution': ['product'] * n,
        'frequencyCategory': ['common'] * n,
        'frequencyCategorySource': ['table'] * n,
        'frequencyCategoryRegimen': ['alone'] * n,
        'pages': [[i + 1, i + 2] for i in range(n)],
        'evidenceQuote': [f'quote {i} | with pipe' for i in range(n)],
        'judgeVerdict': ['accepted'] * n,
    })

    result = checks.wait_section(waiting, rows, {CAPECITABINE: 'Xeloda'}, tmp_path)

    assert result['leakDraw'] == n
    assert pl.read_parquet(tmp_path / 'leak_sample.parquet').height == n
    lines = (tmp_path / 'leak_sample.md').read_text(encoding='utf-8').splitlines()
    table = [line for line in lines if line.startswith('|')]
    assert len(table) == n + 2  # header, separator, one line per row
    for i in range(n):
        assert any(f'event {i}' in line and f'{i + 1},{i + 2}' in line and 'Xeloda' in line for line in table)
        assert any(f'quote {i} \\| with pipe' in line for line in table)
