"""Bake-off, step 2: send every page unit to Claude through Message Batches.

Throwaway spike (D14). Same system prompt and schema (the safety2 prototype's) for both
input forms; only the user content differs:

- ``text``: the Markdown rendering of the unit (``pNN.md``).
- ``pdf``: the cropped pages (``pNN.pdf``) as a document block.

Batch ids are written to ``<out>/state.json`` before polling, so a rerun collects them
instead of paying again. Results land in ``<out>/results/<model>/<variant>/<doc>/<page>.json``.

Usage: python -I run.py <units_dir> <out_dir> --models claude-haiku-5-5 claude-sonnet-5-5
       [--variants text pdf] [--limit N]
"""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
import re
import sys
import time
from pathlib import Path

import google.auth
from anthropic import AnthropicGoogleCloud
from google.auth import impersonated_credentials

sys.path.insert(0, str(Path(__file__).parent))
from schema import AdverseEventExtraction

SERVICE_ACCOUNT = 'clinical-staging-llm@open-targets-eu-dev.iam.gserviceaccount.com'
PROJECT = 'open-targets-eu-dev'
WORKSPACE = 'wrkspc_01PEuYsbEifFUZBttcpwP49Q'
MAX_TOKENS = 32000
EFFORT = 'medium'

TEXT_TASK = (
    'Below is part of section 4.8 "Undesirable effects" of an EU summary of product characteristics. '
    'Extract the adverse events from the part under "Page to extract from" only. A previous page, when '
    'given, is context (for example for a table that continues); do not extract from it. Tables keep their '
    'rows and columns; "<br>" marks a line break inside a cell.\n\n'
)
PDF_TASK = (
    'The attached PDF holds part of section 4.8 "Undesirable effects" of an EU summary of product '
    'characteristics, cropped to the section. Extract the adverse events from the last page only. When the '
    'PDF has two pages, the first is the previous page, given as context (for example for a table that '
    'continues); do not extract from it.'
)


def patch_schema(schema: dict) -> dict:
    """As ``pts.transformers.clinical_mira.moa.claude.patch_schema``."""
    schema = copy.deepcopy(schema)

    def walk(node: object) -> None:
        if isinstance(node, dict):
            if node.get('type') == 'object' or 'properties' in node:
                node['additionalProperties'] = False
                if 'properties' in node:
                    node['required'] = list(node['properties'].keys())
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(schema)
    return schema


def custom_id(model: str, variant: str, unit: str) -> str:
    digest = hashlib.sha256(f'{model}|{variant}|{unit}'.encode()).hexdigest()[:12]
    short = model.replace('claude-', '').split('-')[0]
    return f'{short}-{variant}-{re.sub(r"[^A-Za-z0-9_-]", "_", unit)}'[:50] + f'-{digest}'


def client() -> AnthropicGoogleCloud:
    source, _ = google.auth.default(scopes=['https://www.googleapis.com/auth/cloud-platform'])
    credentials = impersonated_credentials.Credentials(
        source_credentials=source,
        target_principal=SERVICE_ACCOUNT,
        target_scopes=['https://www.googleapis.com/auth/cloud-platform'],
    )
    return AnthropicGoogleCloud(project=PROJECT, workspace_id=WORKSPACE, credentials=credentials)


def content(units_dir: Path, unit: str, variant: str) -> str | list[dict]:
    doc, page = unit.split('/')
    if variant == 'text':
        return TEXT_TASK + (units_dir / doc / f'{page}.md').read_text(encoding='utf-8')
    data = base64.standard_b64encode((units_dir / doc / f'{page}.pdf').read_bytes()).decode()
    return [
        {'type': 'document', 'source': {'type': 'base64', 'media_type': 'application/pdf', 'data': data}},
        {'type': 'text', 'text': PDF_TASK},
    ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('units_dir', type=Path)
    parser.add_argument('out_dir', type=Path)
    parser.add_argument('--models', nargs='+', required=True)
    parser.add_argument('--variants', nargs='+', default=['text', 'pdf'])
    parser.add_argument('--limit', type=int, default=None)
    args = parser.parse_args()

    system_prompt = (Path(__file__).parent / 'system_prompt.txt').read_text(encoding='utf-8')
    schema = patch_schema(AdverseEventExtraction.model_json_schema())
    units = [u['unit'] for u in json.loads((args.units_dir / 'manifest.json').read_text())][: args.limit]

    args.out_dir.mkdir(parents=True, exist_ok=True)
    state_path = args.out_dir / 'state.json'
    state = json.loads(state_path.read_text()) if state_path.exists() else {'batches': [], 'ids': {}}
    api = client()

    def out_path(model: str, variant: str, unit: str) -> Path:
        doc, page = unit.split('/')
        return args.out_dir / 'results' / model / variant / doc / f'{page}.json'

    todo = []
    for model in args.models:
        for variant in args.variants:
            for unit in units:
                cid = custom_id(model, variant, unit)
                state['ids'][cid] = [model, variant, unit]
                if not out_path(model, variant, unit).exists() and cid not in state.get('submitted', []):
                    todo.append((model, variant, unit, cid))

    for model in args.models:
        requests = [
            {
                'custom_id': cid,
                'params': {
                    'model': model,
                    'max_tokens': MAX_TOKENS,
                    'system': [{'type': 'text', 'text': system_prompt, 'cache_control': {'type': 'ephemeral'}}],
                    'messages': [{'role': 'user', 'content': content(args.units_dir, unit, variant)}],
                    'output_config': {'format': {'type': 'json_schema', 'schema': schema}, 'effort': EFFORT},
                },
            }
            for m, variant, unit, cid in todo
            if m == model
        ]
        if not requests:
            continue
        batch = api.messages.batches.create(requests=requests)
        state['batches'].append(batch.id)
        state.setdefault('submitted', []).extend(r['custom_id'] for r in requests)
        state_path.write_text(json.dumps(state, indent=1))
        print(f'submitted {batch.id}: {len(requests)} requests to {model}', flush=True)  # noqa: T201

    for batch_id in state['batches']:
        while (batch := api.messages.batches.retrieve(batch_id)).processing_status != 'ended':
            print(f'{batch_id}: {batch.request_counts}', flush=True)  # noqa: T201
            time.sleep(30)
        errors = 0
        for item in api.messages.batches.results(batch_id):
            model, variant, unit = state['ids'][item.custom_id]
            path = out_path(model, variant, unit)
            path.parent.mkdir(parents=True, exist_ok=True)
            if item.result.type != 'succeeded':
                errors += 1
                path.with_suffix('.error.json').write_text(item.result.model_dump_json(indent=1))
                continue
            message = item.result.message
            text = ''.join(block.text for block in message.content if block.type == 'text')
            path.write_text(json.dumps({'stop_reason': message.stop_reason, 'usage': message.usage.model_dump(),
                                        'output': text}, indent=1))
        print(f'{batch_id}: collected, {errors} errors', flush=True)  # noqa: T201


if __name__ == '__main__':
    main()
