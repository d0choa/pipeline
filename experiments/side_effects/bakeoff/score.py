"""Bake-off, step 3: merge page results per label and score them with the prototype's scorer.

Throwaway spike (D14). For each model x input form, writes a run folder in the prototype's
layout (``<doc>/predictions.json`` + ``extraction_complete``) and scores it with
``safety2.evaluation.exact`` against the gold CSVs, unchanged. Also sums tokens and cost.

Usage: python -I score.py <results_dir> <safety2_src_dir> <gold_dir> <runs_out_dir>
"""

from __future__ import annotations

import json
import sys
import types
from pathlib import Path

# Batch prices, USD per million tokens (Anthropic list, batch = 50%).
PRICES = {'claude-haiku-5-5': (0.05, 0.25), 'claude-sonnet-5-5': (1.00, 5.00)}
CACHE_READ = 0.1  # cache reads cost a tenth of input


def load_scorer(src: Path):
    """Import ``safety2.evaluation.exact`` without the prototype's parser and OpenAI dependencies."""
    runs = types.ModuleType('safety2.runs')
    runs.COMPLETE_MARKER = 'extraction_complete'
    runs.load_run_settings = lambda config: config
    sys.modules['safety2.runs'] = runs
    sys.path.insert(0, str(src))
    from safety2.evaluation import exact

    return exact


def merge(doc_dir: Path) -> tuple[dict, dict]:
    labels, contexts, usage = set(), [], {'input': 0, 'output': 0, 'cache_read': 0, 'pages': 0, 'truncated': 0}
    for page in sorted(doc_dir.glob('p*.json')):
        if page.name.endswith('.error.json'):
            continue
        data = json.loads(page.read_text())
        usage['pages'] += 1
        usage['input'] += data['usage']['input_tokens'] + (data['usage'].get('cache_creation_input_tokens') or 0)
        usage['cache_read'] += data['usage'].get('cache_read_input_tokens') or 0
        usage['output'] += data['usage']['output_tokens']
        if data['stop_reason'] != 'end_turn':
            usage['truncated'] += 1
            continue
        for event in json.loads(data['output']).get('adverse_events') or []:
            name = event.get('adverse_event')
            if not name:
                continue
            labels.add(name)
            contexts.append({'adverse_event': name, 'contexts': event.get('contexts') or []})
    section = {'predicted_labels': sorted(labels), 'predicted_label_contexts': contexts}
    return {'predictions': {'undesirable effects': section}}, usage


def main(results: Path, src: Path, gold: Path, runs_out: Path) -> None:
    exact = load_scorer(src)
    rows = []
    for model_dir in sorted(p for p in results.iterdir() if p.is_dir()):
        for variant_dir in sorted(p for p in model_dir.iterdir() if p.is_dir()):
            run_dir = runs_out / f'{model_dir.name}__{variant_dir.name}'
            total = {'input': 0, 'output': 0, 'cache_read': 0, 'pages': 0, 'truncated': 0}
            for doc_dir in sorted(p for p in variant_dir.iterdir() if p.is_dir()):
                predictions, usage = merge(doc_dir)
                out = run_dir / doc_dir.name
                out.mkdir(parents=True, exist_ok=True)
                (out / 'predictions.json').write_text(json.dumps(predictions, indent=1, ensure_ascii=False))
                (out / 'extraction_complete').write_text('')
                for key in total:
                    total[key] += usage[key]
            summary = exact.evaluate_run(run_dir, gold)
            price_in, price_out = PRICES[model_dir.name]
            cost = (total['input'] * price_in + total['cache_read'] * price_in * CACHE_READ
                    + total['output'] * price_out) / 1e6
            pooled, macro = summary['pooled'], summary['macro']
            rows.append({
                'model': model_dir.name, 'input': variant_dir.name, 'docs': len(summary['documents_evaluated']),
                'pages': total['pages'], 'truncated': total['truncated'],
                'ae_r': pooled['adverse_events']['recall'], 'ae_p': pooled['adverse_events']['precision'],
                'fq_r': pooled['frequency']['recall'], 'fq_p': pooled['frequency']['precision'],
                'ae_r_macro': macro['adverse_events']['recall'], 'ae_p_macro': macro['adverse_events']['precision'],
                'fq_r_macro': macro['frequency']['recall'], 'fq_p_macro': macro['frequency']['precision'],
                'per_doc': summary['per_document'], 'missed': pooled['frequency']['missed_breakdown'],
                'spurious': pooled['frequency']['spurious_breakdown'],
                'tokens_in': total['input'], 'tokens_out': total['output'], 'cost_usd': round(cost, 3),
            })
    (runs_out / 'bakeoff_summary.json').write_text(json.dumps(rows, indent=1))
    print('model              input  AE R  AE P  Fq R  Fq P | macro AE R  AE P  Fq R  Fq P | cost   trunc')  # noqa: T201
    for r in rows:
        print(  # noqa: T201
            f"{r['model']:<18} {r['input']:<5} {r['ae_r']:.2f}  {r['ae_p']:.2f}  {r['fq_r']:.2f}  {r['fq_p']:.2f} |"
              f"       {r['ae_r_macro']:.2f}  {r['ae_p_macro']:.2f}  {r['fq_r_macro']:.2f}  {r['fq_p_macro']:.2f} |"
              f" ${r['cost_usd']:<5} {r['truncated']}")


if __name__ == '__main__':
    main(*(Path(a) for a in sys.argv[1:5]))
