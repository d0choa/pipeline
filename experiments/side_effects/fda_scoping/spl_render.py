"""Render one SPL section (by LOINC code) to text with simplified HTML tables and numbered footnotes.

Importable: render_section_by_code(xml_bytes, code) -> str
"""

from defusedxml.ElementTree import fromstring

NS = '{urn:hl7-org:v3}'


def tag(e):
    return e.tag.replace(NS, '')


def inline(e, notes):
    s = e.text or ''
    for c in e:
        t = tag(c)
        if t == 'footnote':
            notes.append(' '.join(inline(c, []).split()))
            s += f'[{len(notes)}]'
        elif t == 'br':
            s += ' / '
        elif t == 'renderMultiMedia':
            s += '[figure]'
        elif t in ('table', 'list'):
            s += '\n' + block(c, notes) + '\n'
        else:
            s += inline(c, notes)
        s += c.tail or ''
    return s


def cell(c, notes):
    attrs = ''.join(f' {a}="{c.get(a)}"' for a in ('colspan', 'rowspan') if c.get(a) and c.get(a) != '1')
    return f'<{tag(c)}{attrs}>' + ' '.join(inline(c, notes).split()) + f'</{tag(c)}>'


def row(tr, notes):
    """One table row as HTML, keeping only its cells."""
    return '<tr>' + ''.join(cell(c, notes) for c in tr if tag(c) in ('td', 'th')) + '</tr>'


def table(t, notes):
    out = ['<table>']
    tnotes = []
    cap = t.find(NS + 'caption')
    if cap is not None:
        out.append('<caption>' + ' '.join(inline(cap, tnotes).split()) + '</caption>')
    for part in ('thead', 'tbody', 'tfoot'):
        for p in t.findall(NS + part):
            out.append(f'<{part}>')
            out.extend(row(tr, tnotes) for tr in p.findall(NS + 'tr'))
            out.append(f'</{part}>')
    out.extend(row(tr, tnotes) for tr in t.findall(NS + 'tr'))
    out.append('</table>')
    if tnotes:
        out.append('Table footnotes: ' + ' '.join(f'[{i + 1}] {n}' for i, n in enumerate(tnotes)))
    return '\n'.join(out)


def block(e, notes):
    t = tag(e)
    if t == 'table':
        return table(e, notes)
    if t == 'list':
        return '\n'.join('- ' + ' '.join(inline(i, notes).split()) for i in e.findall(NS + 'item'))
    return ' '.join(inline(e, notes).split())


def render(sec, depth=1):
    out = []
    ti = sec.find(NS + 'title')
    if ti is not None and ' '.join(''.join(ti.itertext()).split()):
        out.append('#' * depth + ' ' + ' '.join(''.join(ti.itertext()).split()))
    for child in sec:
        t = tag(child)
        if t == 'text':
            notes = []
            if (child.text or '').strip():
                out.append(' '.join(child.text.split()))
            for b in child:
                r = block(b, notes)
                if r.strip():
                    out.append(r)
                if (b.tail or '').strip():
                    out.append(' '.join(b.tail.split()))
            if notes:
                out.append('Footnotes: ' + ' '.join(f'[{i + 1}] {n}' for i, n in enumerate(notes)))
        elif t == 'component':
            out.extend(render(s, depth + 1) for s in child.findall(NS + 'section'))
    return '\n\n'.join(x for x in out if x)


def render_section_by_code(xml_bytes, code):
    root = fromstring(xml_bytes)
    for sec in root.iter(NS + 'section'):
        c = sec.find(NS + 'code')
        if c is not None and c.get('code') == code:
            return render(sec)
    return ''


def meta(xml_bytes):
    root = fromstring(xml_bytes)
    g = lambda p, a='value': root.find(p).get(a) if root.find(p) is not None else None
    return {
        'set_id': g(NS + 'setId', 'root'),
        'version': g(NS + 'versionNumber'),
        'effective': g(NS + 'effectiveTime'),
        'doc_type': g(NS + 'code', 'displayName'),
    }
