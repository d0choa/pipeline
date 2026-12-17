"""Summarise openFDA label partitions into per-label features (jsonl) and Rx-like AR texts (jsonl).

Usage: python -I summarise_labels.py OUTDIR ZIP [ZIP ...]
"""

import hashlib
import json
import pathlib
import re
import sys
import zipfile


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


out = pathlib.Path(sys.argv[1])
DRUG_FACTS = (
    'purpose',
    'keep_out_of_reach_of_children',
    'active_ingredient',
    'do_not_use',
    'stop_use',
    'ask_doctor',
    'when_using',
    'ask_doctor_or_pharmacist',
)
TEXT_FIELDS = (
    'spl_product_data_elements',
    'package_label_principal_display_panel',
    'indications_and_usage',
    'purpose',
    'active_ingredient',
    'description',
    'spl_unclassified_section',
    'dosage_and_administration',
    'warnings',
)
FLAGS = {
    'homeopathic': re.compile(r'\bhomeopathic\b|\bhpus\b|\bhomoeopathic\b'),
    'sunscreen': re.compile(r'\bsunscreen\b|\bspf\b|broad spectrum'),
    'hand_antiseptic': re.compile(
        r'hand sanitizer|hand sanitiser|antiseptic hand|hand ?wash|hand soap|'
        r'antibacterial soap|antimicrobial soap|antiseptic'
    ),
    'lozenge': re.compile(r'\blozenges?\b|cough drops?'),
    'cosmetic': re.compile(
        r'moisturi[sz]|lip balm|\bfoundation\b|cosmetic|toothpaste|mouthwash|shampoo|deodorant|antiperspirant'
    ),
    'rx_only': re.compile(r'\brx only\b|℞ only|\brx\s*only\b'),
    'device': re.compile(r'\bdevice\b'),
    'veterinary': re.compile(r'veterinary|for animal use|not for human use'),
}


def joined(r, k):
    v = r.get(k)
    if v is None:
        return ''
    return '\n'.join(v) if isinstance(v, list) else str(v)


def norm(t):
    return re.sub(r'[^a-z]+', '', t.lower())


with (out / 'labels.jsonl').open('a') as feat, (out / 'ar_texts.jsonl').open('a') as artxt:
    for zpath in sys.argv[2:]:
        z = zipfile.ZipFile(zpath)
        res = json.load(z.open(z.namelist()[0]))['results']
        part = pathlib.Path(zpath).name[11:15]
        for r in res:
            of = r.get('openfda') or {}
            keys = set(r)
            pt = (of.get('product_type') or [None])[0]
            if pt == 'HUMAN PRESCRIPTION DRUG':
                cls = 'rx_h'
            elif pt == 'HUMAN OTC DRUG':
                cls = 'otc_h'
            elif pt:
                cls = 'other_h'
            else:
                df = any(k in keys for k in DRUG_FACTS)
                rxsec = 'adverse_reactions' in keys or (
                    'indications_and_usage' in keys
                    and (
                        {
                            'contraindications',
                            'clinical_pharmacology',
                            'warnings_and_cautions',
                            'dosage_forms_and_strengths',
                        }
                        & keys
                    )
                )
                cls = 'rx_like' if (rxsec and not df) else ('otc_like' if df else ('mixed' if rxsec else 'other'))
            text = '\n'.join(joined(r, k) for k in TEXT_FIELDS).lower()
            flags = [f for f, rx in FLAGS.items() if rx.search(text)]
            ar = joined(r, 'adverse_reactions')
            tables = r.get('adverse_reactions_table') or []
            row = {
                'part': part,
                'set_id': r.get('set_id'),
                'id': r.get('id'),
                'version': r.get('version'),
                'effective_time': r.get('effective_time'),
                'cls': cls,
                'product_type': pt,
                'appno': of.get('application_number'),
                'orig_pack': (of.get('is_original_packager') or [None])[0],
                'substance': of.get('substance_name'),
                'unii': of.get('unii'),
                'rxcui': of.get('rxcui'),
                'route': of.get('route'),
                'brand': of.get('brand_name'),
                'generic': of.get('generic_name'),
                'manufacturer': of.get('manufacturer_name'),
                'pharm_class_epc': of.get('pharm_class_epc'),
                'spde': joined(r, 'spl_product_data_elements')[:400],
                'flags': flags,
                'sections': sorted(
                    k for k in keys if k not in ('openfda', 'set_id', 'id', 'version', 'effective_time')
                ),
                'len': {
                    k: len(joined(r, k))
                    for k in (
                        'adverse_reactions',
                        'warnings_and_cautions',
                        'warnings',
                        'precautions',
                        'boxed_warning',
                        'indications_and_usage',
                        'general_precautions',
                    )
                },
                'ar_tables': len(tables),
                'ar_tables_len': sum(len(t) for t in tables),
                'ar_hash': hashlib.sha1(ar.encode()).hexdigest()[:16] if ar else None,
                'ar_nhash': hashlib.sha1(norm(ar).encode()).hexdigest()[:16] if ar else None,
            }
            feat.write(json.dumps(row) + '\n')
            if ar and cls in ('rx_h', 'rx_like', 'mixed', 'other_h'):
                artxt.write(
                    json.dumps({
                        'set_id': r.get('set_id'),
                        'ar': ar,
                        'tables': tables,
                        'wac': joined(r, 'warnings_and_cautions'),
                        'warnings': joined(r, 'warnings'),
                        'precautions': joined(r, 'precautions'),
                        'boxed': joined(r, 'boxed_warning'),
                    })
                    + '\n'
                )
        del res
        say('done', zpath, flush=True)
