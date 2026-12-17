"""FDA extraction spike: the EMA v7 rules prompt on FDA section 6 units, SPL-rendered vs openFDA-flattened.

Usage: python -I spike.py build RUN_DIR DATA_DIR, then submit, collect and report with RUN_DIR.
DATA_DIR holds spike-spl/, spike-openfda/ and tac-spl/ (downloaded labels).
"""

import copy
import importlib.util
import json
import pathlib
import sys
import time

import google.auth
from anthropic import AnthropicGoogleCloud
from google.auth import impersonated_credentials


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[2] / 'pts/src/pts/transformers/clinical_mira/side_effects'


def load(name, path):
    """Import a module from a file path."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


spl_render = load('spl_render', HERE / 'spl_render.py')
cmd, run = sys.argv[1], pathlib.Path(sys.argv[2])
B = pathlib.Path(sys.argv[3]) if cmd == 'build' else None
MODEL, EFFORT, MAX_TOKENS = 'claude-haiku-5-5', 'medium', 32000
SPL_TASK = (
    'Below is the "Adverse Reactions" section of a US prescribing information (structured product labeling), '
    'rendered as text. Headings start with "#". Tables are HTML with their caption, header rows and cell spans; '
    'a footnote marker such as [1] refers to the footnote text given after the table or paragraph. '
    'Extract the adverse events from the whole section.\n\n'
)
OFDA_TASK = (
    'Below is the "Adverse Reactions" section of a US prescribing information as openFDA gives it: plain text, '
    'with tables flattened into the running text. Extract the adverse events from the whole section.\n\n'
)
LABELS = {
    'faf3dd6a-9cd0-39c2-0d2e-232cb3f67565': 'jardiance',
    'e0e6412f-50b4-4fd4-9364-62818d121a07': 'ibrance',
    '10db92f9-2300-4a80-836b-673e1ae91610': 'xarelto',
    'a90915ca-f9d3-4fff-8370-d5dc4cdfc521': 'benicar_hct',
    '0913db35-3f08-4d82-8394-486bd9a487c4': 'acetazolamide',
    '96e931f5-51ae-4bdf-a441-bb0dd26d4c0e': 'jylamvo',
    '0280849d-5c78-4a9d-8941-4eab429f6bd8': 'shingrix',
}
TAC = {'striverdi_2016': 'tac-spl/Striverdi_v3.xml', 'xofigo_2016': 'tac-spl/Xofigo_v2.xml'}


def patch_schema(schema):
    schema = copy.deepcopy(schema)

    def walk(n):
        if isinstance(n, dict):
            if n.get('type') == 'object' or 'properties' in n:
                n['additionalProperties'] = False
                if 'properties' in n:
                    n['required'] = list(n['properties'].keys())
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)

    walk(schema)
    return schema


def schemas():
    spec = importlib.util.spec_from_file_location('se_schemas', REPO / 'schemas.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


if cmd == 'build':
    (run / 'units').mkdir(parents=True, exist_ok=True)
    units = {}
    for sid, name in LABELS.items():
        units[f'{name}__spl'] = SPL_TASK + spl_render.render_section_by_code(
            (B / 'spike-spl' / f'{sid}.xml').read_bytes(), '34084-4'
        )
        of = B / 'spike-openfda' / f'{sid}.json'
        if of.exists():
            units[f'{name}__openfda'] = OFDA_TASK + '\n'.join(json.loads(of.read_text())['adverse_reactions'])
    for name, path in TAC.items():
        units[f'{name}__spl'] = SPL_TASK + spl_render.render_section_by_code((B / path).read_bytes(), '34084-4')
    system = (REPO / 'prompts/extract_v7.txt').read_text(encoding='utf-8')
    schema = patch_schema(schemas().SideEffectExtraction.model_json_schema())
    reqs = []
    for uid, text in units.items():
        (run / 'units' / f'{uid}.txt').write_text(text)
        reqs.append({
            'custom_id': uid,
            'params': {
                'model': MODEL,
                'max_tokens': MAX_TOKENS,
                'system': [{'type': 'text', 'text': system, 'cache_control': {'type': 'ephemeral'}}],
                'messages': [{'role': 'user', 'content': text}],
                'output_config': {'format': {'type': 'json_schema', 'schema': schema}, 'effort': EFFORT},
            },
        })
    (run / 'requests.json').write_text(json.dumps(reqs))
    say(len(reqs), 'requests;', {r['custom_id']: len(r['params']['messages'][0]['content']) for r in reqs})
    sys.exit()


def client():
    src, _ = google.auth.default(scopes=['https://www.googleapis.com/auth/cloud-platform'])
    cred = impersonated_credentials.Credentials(
        source_credentials=src,
        target_principal='clinical-staging-llm@open-targets-eu-dev.iam.gserviceaccount.com',
        target_scopes=['https://www.googleapis.com/auth/cloud-platform'],
    )
    return AnthropicGoogleCloud(
        project='open-targets-eu-dev', workspace_id='wrkspc_01PEuYsbEifFUZBttcpwP49Q', credentials=cred
    )


state_p = run / 'state.json'
state = json.loads(state_p.read_text()) if state_p.exists() else {}
if cmd == 'submit':
    if state.get('batch_id'):
        sys.exit(f'already submitted: {state["batch_id"]}')
    reqs = json.loads((run / 'requests.json').read_text())
    b = client().messages.batches.create(requests=reqs)
    state['batch_id'] = b.id
    state_p.write_text(json.dumps(state))
    say('submitted', b.id, b.processing_status)
elif cmd == 'collect':
    api = client()
    bid = state['batch_id']
    while True:
        b = api.messages.batches.retrieve(bid)
        say(time.strftime('%H:%M:%S'), b.processing_status, b.request_counts, flush=True)
        if b.processing_status == 'ended':
            break
        time.sleep(60)
    (run / 'results').mkdir(exist_ok=True)
    for r in api.messages.batches.results(bid):
        (run / 'results' / f'{r.custom_id}.json').write_text(r.model_dump_json())
    say('collected')
elif cmd == 'report':
    IN, OUT, CW, CR = (
        0.05,
        0.25,
        0.0625,
        0.005,
    )  # Haiku 5.5 batch $/MTok (<=100k prompt): input, output, 5m cache write, cache read
    tot = 0.0
    for f in sorted((run / 'results').glob('*.json')):
        r = json.loads(f.read_text())
        res = r['result']
        if res['type'] != 'succeeded':
            say(f.stem, res['type'])
            continue
        m = res['message']
        u = m['usage']
        cost = (
            u['input_tokens'] * IN
            + u['output_tokens'] * OUT
            + (u.get('cache_creation_input_tokens') or 0) * CW
            + (u.get('cache_read_input_tokens') or 0) * CR
        ) / 1e6
        tot += cost
        text = ''.join(c.get('text', '') for c in m['content'] if c['type'] == 'text')
        try:
            ev = json.loads(text)['adverse_events']
        except Exception:
            ev = None
        say(
            f'{f.stem:28s} stop={m["stop_reason"]:10s} in={u["input_tokens"]:6d} '
            f'cw={u.get("cache_creation_input_tokens") or 0:5d} cr={u.get("cache_read_input_tokens") or 0:5d} '
            f'out={u["output_tokens"]:6d} ${cost:.4f} events={len(ev) if ev is not None else "parse-fail"}'
        )
        (run / 'parsed').mkdir(exist_ok=True)
        if ev is not None:
            (run / 'parsed' / f'{f.stem}.json').write_text(json.dumps(ev, indent=1))
    say(f'total ${tot:.4f}')
