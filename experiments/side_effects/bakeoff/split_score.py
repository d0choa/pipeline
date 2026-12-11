"""Bake-off: score frequency categories and percentages separately.

Throwaway spike (D14). The prototype's frequency tuple (event, prefix, number, word) fails
when the gold keeps a category and a percentage on separate rows but a prediction puts
them in one context. Under the two-layer output (D8) they are separate anyway, so this
scores (event, category) pairs and (event, prefix, number) triples on their own, pooled
over labels, with the prototype's normalisation. Also reports exact event-name matching.

Usage: python -I split_score.py <safety2_src_dir> <gold_dir> <run_dir> [<run_dir> ...]
       A run dir holds ``<doc>/predictions.json`` (the prototype's layout).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from score import load_scorer

SECTION = 'undesirable effects'


def pairs(exact, groups: list[dict]) -> tuple[set, set]:
    words, numbers = set(), set()
    for group in groups or []:
        event = exact.normalise_label(group.get('adverse_event'))
        if event is None:
            continue
        for context in group.get('contexts') or []:
            word = exact.normalise_label(context.get('frequency_word'))
            number = exact.normalise_number(context.get('frequency_percent'))
            if word is not None:
                words.add((event, word))
            if number is not None:
                numbers.add((event, exact.normalise_prefix(context.get('frequency_prefix')), number))
    return words, numbers


def rp(tp: int, fp: int, fn: int) -> str:
    return f'{tp / (tp + fn):.2f}/{tp / (tp + fp):.2f}' if tp else '0.00/0.00'


def main(src: Path, gold_dir: Path, runs: list[Path]) -> None:
    exact = load_scorer(src)
    print(f'{"run":<44}{"events":>11}{"category":>11}{"percent":>11}   (recall/precision, pooled)')  # noqa: T201
    for run in runs:
        counts = {k: [0, 0, 0] for k in ('events', 'category', 'percent')}
        for gold_csv in sorted(gold_dir.glob('*.csv')):
            predictions = run / gold_csv.stem / 'predictions.json'
            if not predictions.exists():
                continue
            gold = exact.build_gold_doc(gold_csv, gold_csv.stem)['gold'][SECTION]
            pred = json.loads(predictions.read_text())['predictions'][SECTION]
            g_events = {exact.normalise_label(x) for x in gold['gold_labels']} - {None}
            p_events = {exact.normalise_label(x) for x in pred['predicted_labels']} - {None}
            sets = {
                'events': (p_events, g_events),
                'category': (
                    pairs(exact, pred['predicted_label_contexts'])[0],
                    pairs(exact, gold['gold_label_contexts'])[0],
                ),
                'percent': (
                    pairs(exact, pred['predicted_label_contexts'])[1],
                    pairs(exact, gold['gold_label_contexts'])[1],
                ),
            }
            for key, (p, g) in sets.items():
                counts[key][0] += len(p & g)
                counts[key][1] += len(p - g)
                counts[key][2] += len(g - p)
        print(f'{run.name:<44}' + ''.join(f'{rp(*counts[k]):>11}' for k in counts))  # noqa: T201


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]), [Path(a) for a in sys.argv[3:]])
