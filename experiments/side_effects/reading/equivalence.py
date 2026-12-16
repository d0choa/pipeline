"""Page units built by ``units.py`` at a commit against those of the code on the path, per product. No Claude calls.

The commit's ``units.py`` is imported from a scratch worktree (it imports nothing from ``pts``). For each product it
compares the unit count, then each unit's fields in order (``unit_key``, ``smpc_id``, ``page``, ``page_text``,
``page_text_alt``, ``context_text``, ``context_page``, ``has_context`` and the sha256 of the cropped PDF, its save
date and trailer id masked: pdfium writes new ones on every save), and times
each side's ``build_units``. It writes one JSON line a product and prints a summary.

Usage (from ``pts``):
    uv run --frozen python -I ../experiments/side_effects/reading/equivalence.py MANIFEST PDF_DIR OUT.jsonl
        [--commit 7e817aba] [--workers 1]
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import ModuleType

from pts.transformers.clinical_mira.side_effects import units as new_units

UNITS = 'pts/src/pts/transformers/clinical_mira/side_effects/units.py'
FIELDS = [
    'unit_key',
    'smpc_id',
    'page',
    'page_text',
    'page_text_alt',
    'context_text',
    'context_page',
    'has_context',
]

# pdfium stamps every save with these, so two saves of the same pages differ in them only
VOLATILE = re.compile(rb'/CreationDate\(D:[^)]*\)|/ID\s*\[<[0-9A-Fa-f]*>\s*<[0-9A-Fa-f]*>\]')

_old: ModuleType | None = None


def _load(path: str) -> None:
    global _old  # noqa: PLW0603
    spec = importlib.util.spec_from_file_location('units_at_commit', path)
    assert spec is not None and spec.loader is not None
    _old = importlib.util.module_from_spec(spec)
    sys.modules['units_at_commit'] = _old
    spec.loader.exec_module(_old)


def _rows(units: list) -> list[dict]:
    return [
        {**{f: getattr(u, f) for f in FIELDS}, 'pdf_sha256': hashlib.sha256(VOLATILE.sub(b'', u.pdf)).hexdigest()}
        for u in units
    ]


def _timed(module: ModuleType, pdf: bytes, number: str) -> tuple[list[dict] | str, float]:
    start = time.perf_counter()
    try:
        result: list[dict] | str = _rows(module.build_units(pdf, number))
    except Exception as e:
        result = f'{type(e).__name__}: {e}'
    return result, time.perf_counter() - start


def compare(task: tuple[str, str, str]) -> dict:
    number, name, path = task
    assert _old is not None
    pdf = Path(path).read_bytes()
    old, old_seconds = _timed(_old, pdf, number)
    new, new_seconds = _timed(new_units, pdf, number)
    row = {
        'emaProductNumber': number,
        'medicineName': name,
        'old_seconds': round(old_seconds, 2),
        'new_seconds': round(new_seconds, 2),
    }
    if isinstance(old, str) or isinstance(new, str):
        return {
            **row,
            'identical': old == new,
            'old_error': old if isinstance(old, str) else None,
            'new_error': new if isinstance(new, str) else None,
        }
    first = next(
        (
            {'unit': n, 'field': f}
            for n, (a, b) in enumerate(zip(old, new, strict=False))
            for f in [*FIELDS, 'pdf_sha256']
            if a[f] != b[f]
        ),
        None,
    )
    return {
        **row,
        'old_units': len(old),
        'new_units': len(new),
        'identical': len(old) == len(new) and first is None,
        'first_difference': first,
        'new_smpcs': sorted({u['smpc_id'] for u in new}),
        'new_pages': [u['page'] for u in new],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('manifest', type=Path)
    parser.add_argument('pdf_dir', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--commit', default='7e817aba')
    parser.add_argument('--workers', type=int, default=1)
    args = parser.parse_args()

    products = [json.loads(line) for line in args.manifest.read_text().splitlines() if line.strip()]
    tasks = [
        (p['emaProductNumber'], p['medicineName'], str(args.pdf_dir / p['pdfPath'].rpartition('/')[2]))
        for p in products
        if p['status'] == 'downloaded'
    ]
    repo = Path(subprocess.check_output(['git', 'rev-parse', '--show-toplevel'], text=True).strip())
    with tempfile.TemporaryDirectory() as scratch:
        worktree = Path(scratch) / 'old'
        subprocess.run(['git', '-C', str(repo), 'worktree', 'add', '--detach', str(worktree), args.commit], check=True)
        try:
            path = str(worktree / UNITS)
            _load(path)
            with ProcessPoolExecutor(args.workers, initializer=_load, initargs=(path,)) as pool:
                results = list(pool.map(compare, tasks))
        finally:
            subprocess.run(['git', '-C', str(repo), 'worktree', 'remove', '--force', str(worktree)], check=True)

    args.out.write_text(''.join(json.dumps(r) + '\n' for r in results))
    identical = [r for r in results if r['identical']]
    print(f'{len(identical)} of {len(results)} products identical')  # noqa: T201
    print(  # noqa: T201
        f'units old {sum(r.get("old_units", 0) for r in results)}, new {sum(r.get("new_units", 0) for r in results)}'
    )
    for r in results:
        if not r['identical']:
            print('DIFFERENT', json.dumps(r))  # noqa: T201
    old_s = sum(r['old_seconds'] for r in results)
    new_s = sum(r['new_seconds'] for r in results)
    print(  # noqa: T201
        f'seconds per PDF: old {old_s / len(results):.2f}, new {new_s / len(results):.2f} '
        f'(total {old_s:.0f} s vs {new_s:.0f} s, {old_s / new_s:.1f}x)'
    )


if __name__ == '__main__':
    main()
