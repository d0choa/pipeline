"""Outline of an SPL XML: section codes, titles, depth, tables, footnotes, and % counts.

Usage: python -I spl_outline.py SPL.xml [--text CODE]
"""

import sys

from defusedxml.ElementTree import parse


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


NS = '{urn:hl7-org:v3}'
root = parse(sys.argv[1]).getroot()


def title(sec):
    t = sec.find(NS + 'title')
    return ' '.join(''.join(t.itertext()).split()) if t is not None else ''


def walk(sec, depth):
    code = sec.find(NS + 'code')
    c = code.get('code') if code is not None else ''
    own = ' '.join(''.join(x.itertext()) for x in sec.findall(NS + 'text'))
    direct_tables = sum(len(x.findall('.//' + NS + 'table')) for x in sec.findall(NS + 'text'))
    say(
        f'{"  " * depth}{c:9s} {title(sec)[:80]!r} chars={len(" ".join(own.split()))} '
        f'tables={direct_tables} pct={own.count("%")}'
    )
    for comp in sec.findall(NS + 'component'):
        for s in comp.findall(NS + 'section'):
            walk(s, depth + 1)


body = root.find(NS + 'component/' + NS + 'structuredBody')
for comp in body.findall(NS + 'component'):
    for s in comp.findall(NS + 'section'):
        walk(s, 0)
if len(sys.argv) > 3 and sys.argv[2] == '--text':
    for sec in root.iter(NS + 'section'):
        code = sec.find(NS + 'code')
        if code is not None and code.get('code') == sys.argv[3]:
            say('=' * 30, title(sec))
            say(' '.join(''.join(sec.itertext()).split())[:6000])
            break
