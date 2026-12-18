"""Write the Part C sample manifest: the 100-product sample plus the labels plan C names.

Every row is the release manifest's own row for its number (current PDF, dates and status); a ``sample-100`` row keeps
its ``sampleStratum``, a listed one gets :py:data:`LISTED_STRATUM`. The script fails on a number or name the manifest
does not have.

Usage (from ``pts``), with local copies of the release's manifest and of the 2026-12-10 ``sample-100.jsonl``:
    uv run --frozen python -I ../experiments/side_effects/partC/sample_manifest.py MANIFEST SAMPLE100 OUT
OUT is the ``sample-c.jsonl`` to write, copied to ``<release>/input/ema/sample-c.jsonl``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'fullrun'))

from score_gold import IDS

GOLD = tuple(IDS)
"""The gold medicines of ``fullrun/score_gold.py`` still authorised."""
LISTED = {
    # the gold medicines (a reader label among them keeps its name below)
    **dict.fromkeys(GOLD, 'gold'),
    # the readers' labels (Kyinsu, Onbrez and Ultibro by name, see NAMED)
    'EMEA/H/C/003820': 'Keytruda',
    'EMEA/H/C/003853': 'Ibrance',
    'EMEA/H/C/000823': 'Thalidomide BMS',
    'EMEA/H/C/004075': 'Afstyla',
    'EMEA/H/C/005269': 'Kaftrio',
    'EMEA/H/C/002494': 'Kalydeco',
    'EMEA/H/C/004953': 'Rybelsus',
    # the withdrawn gold labels
    'EMEA/H/C/001178': 'Olanzapine Apotex',
    'EMEA/H/C/000249': 'Sustiva',
    # Docetaxel Mylan 002317 is left out: EMA files its PDF under the never-authorised 001193 (backlog: intake rule
    # for documents filed under a never-authorised sibling)
    # cystic fibrosis and oncology
    'EMEA/H/C/003954': 'Orkambi',
    'EMEA/H/C/004682': 'Symkevi',
    'EMEA/H/C/006382': 'Alyftrek',
    'EMEA/H/C/004143': 'Tecentriq',
    'EMEA/H/C/004480': 'Yescarta',
    # semaglutide
    'EMEA/H/C/005422': 'Wegovy',
    'EMEA/H/C/006426': 'Kayshild',
    # design goal 3 (Tecentriq above)
    'EMEA/H/C/002386': 'Capecitabine Accord',
    'EMEA/H/C/000709': 'Sprycel',
    'EMEA/H/C/000717': 'Revlimid',
    'EMEA/H/C/003985': 'Opdivo',
    'EMEA/H/C/003728': 'Akynzeo',
    # the intake fixes
    'EMEA/H/C/005865': 'Tecvayli',
    'EMEA/H/C/006302': 'Pomalidomide Teva',
}
"""The numbers plan C lists, to what they are."""
NAMED = ('Kyinsu', 'Onbrez', 'Ultibro')
"""Reader labels found by name: the first word of the manifest's ``medicineName``."""
LISTED_STRATUM = 'plan C listed'


def _number_of(manifest: list[dict[str, Any]], name: str) -> str:
    """The one manifest number whose medicine name is ``name`` or starts with it as a word."""
    found = {
        row['emaProductNumber']
        for row in manifest
        if (row['medicineName'] or '') == name or (row['medicineName'] or '').startswith(f'{name} ')
    }
    if len(found) != 1:
        msg = f'{name}: {len(found)} manifest numbers ({sorted(found)}), not one'
        raise ValueError(msg)
    return found.pop()


def sample_c(manifest: list[dict[str, Any]], sample100: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The sample's numbers, then the listed ones not already in it, each as the manifest's row.

    Raises:
        ValueError: A number, or a reader label's name, is not in the manifest.
    """
    by_number = {row['emaProductNumber']: row for row in manifest}
    strata = {row['emaProductNumber']: row.get('sampleStratum') for row in sample100}
    numbers = list(dict.fromkeys([*strata, *(_number_of(manifest, name) for name in NAMED), *LISTED]))
    missing = [number for number in numbers if number not in by_number]
    if missing:
        msg = f'not in the manifest: {", ".join(missing)}'
        raise ValueError(msg)
    return [{**by_number[number], 'sampleStratum': strata.get(number, LISTED_STRATUM)} for number in numbers]


def _read(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def main() -> None:
    manifest, sample100, out = map(Path, sys.argv[1:4])
    rows = sample_c(_read(manifest), _read(sample100))
    out.write_text(''.join(json.dumps(row) + '\n' for row in rows), encoding='utf-8')
    added = sum(row['sampleStratum'] == LISTED_STRATUM for row in rows)
    sys.stdout.write(f'{len(rows)} products ({added} beyond sample-100) -> {out}\n')


if __name__ == '__main__':
    main()
