from typing import get_args

from pts.transformers.clinical_mira.moa.claude import patch_schema
from pts.transformers.clinical_mira.side_effects.schemas import (
    JudgeVerdict,
    SideEffect,
    SideEffectExtraction,
    load_prompt,
)


def _objects(node: object) -> list[dict]:
    found = []
    if isinstance(node, dict):
        if node.get('type') == 'object' or 'properties' in node:
            found.append(node)
        for value in node.values():
            found.extend(_objects(value))
    elif isinstance(node, list):
        for item in node:
            found.extend(_objects(item))
    return found


def test_schema_is_structured_output_ready():
    for model in (SideEffectExtraction, JudgeVerdict):
        objects = _objects(patch_schema(model.model_json_schema()))
        assert objects
        for obj in objects:
            assert obj['additionalProperties'] is False
            assert obj['required'] == list(obj['properties'])


def test_prompt_mentions_assertion_values():
    prompt = load_prompt('extract_v2')
    assertion = SideEffect.model_fields['assertion'].annotation
    for value in get_args(assertion):
        assert value in prompt


def test_judge_prompt_loads():
    assert 'unclear' in load_prompt('judge')
