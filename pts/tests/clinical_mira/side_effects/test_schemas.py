from typing import get_args

import pytest

from pts.transformers.clinical_mira.moa.claude import patch_schema
from pts.transformers.clinical_mira.side_effects.schemas import (
    JudgeVerdict,
    SideEffect,
    SideEffectExtraction,
    SideEffectExtractionV8,
    extraction_schema,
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
    for model in (SideEffectExtraction, SideEffectExtractionV8, JudgeVerdict):
        objects = _objects(patch_schema(model.model_json_schema()))
        assert objects
        for obj in objects:
            assert obj['additionalProperties'] is False
            assert obj['required'] == list(obj['properties'])


def test_prompt_mentions_assertion_values():
    prompt = load_prompt('extract_v3')
    assertion = SideEffect.model_fields['assertion'].annotation
    for value in get_args(assertion):
        assert value in prompt


def test_judge_prompt_loads():
    assert 'unclear' in load_prompt('judge')


def test_extract_v3_prompt_rules():
    prompt = load_prompt('extract_v3').lower()
    for phrase in (
        'footnote markers',
        'section headings',
        'signs or symptoms',
        'similar rate',
        'other_product',
        'must contain the adverse event',
        'continues from the previous page',
        '"not known"',
    ):
        assert phrase in prompt


def test_assertion_accepts_other_product():
    effect = SideEffect.model_validate({
        'adverse_event': 'inhibitor development',
        'assertion': 'other_product',
        'contexts': [],
    })

    assert effect.assertion == 'other_product'


def test_role_and_parent_event_default_to_reaction():
    v3 = SideEffect.model_validate({'adverse_event': 'nausea', 'assertion': 'observed', 'contexts': []})
    assert v3.role == 'reaction'
    assert v3.parent_event is None

    tagged = SideEffect.model_validate({
        'adverse_event': 'tremor',
        'assertion': 'observed',
        'role': 'manifestation',
        'parent_event': 'parkinsonism',
        'contexts': [],
    })
    assert (tagged.role, tagged.parent_event) == ('manifestation', 'parkinsonism')


def test_extract_v4_prompt_tags_roles():
    prompt = load_prompt('extract_v4')
    for phrase in ('"grouping"', '"manifestation"', 'parent_event', '"reaction"', 'system organ class'):
        assert phrase in prompt
    assert 'Do not extract signs or symptoms' not in prompt


# Kalydeco (EMEA/H/C/002494) Table 4, as a v7 output gives it
KALYDECO_V7 = {
    'adverse_events': [
        {
            'adverse_event': 'Influenza',
            'term_canonical': None,
            'assertion': 'observed',
            'role': 'reaction',
            'parent_event': None,
            'contexts': [
                {
                    'frequency_word': 'common',
                    'table_location': 'Table 4: Adverse reactions',
                    'evidence_quote': 'Influenza† common',
                    'source': 'clinical_trial',
                }
            ],
        }
    ]
}


def test_v8_parses_v7_shaped_output():
    parsed = SideEffectExtractionV8.model_validate(KALYDECO_V7)

    assert parsed.footnotes == []
    assert parsed.scope_statements == []
    context = parsed.adverse_events[0].contexts[0]
    assert context.row_marks == []
    assert (context.table_number, context.table_caption, context.column_header, context.term_as_written) == (
        None,
        None,
        None,
        None,
    )


def test_extraction_schema_follows_the_prompt():
    assert extraction_schema('extract_v8') is SideEffectExtractionV8
    for prompt in ('extract_v2', 'extract_v3', 'extract_v4', 'extract_v5', 'extract_v6', 'extract_v7'):
        assert extraction_schema(prompt) is SideEffectExtraction


def test_extraction_schema_rejects_an_unknown_prompt():
    with pytest.raises(ValueError, match='unknown extraction prompt'):
        extraction_schema('extract_v9')  # type: ignore[arg-type]
