"""The schema sent to the Claude API must use only what the API accepts, and mean the same thing."""
import copy
import json

import jsonschema
import pytest

from donation_intake.backends.anthropic_api import MAX_UNIONS, api_schema, count_unions, from_api_result


@pytest.fixture(scope="module")
def schemas(cfg):
    return cfg.schema, api_schema(copy.deepcopy(cfg.schema))


def _nodes(n):
    if isinstance(n, dict):
        yield n
        for v in n.values():
            yield from _nodes(v)
    elif isinstance(n, list):
        for v in n:
            yield from _nodes(v)


def test_only_supported_keywords(schemas):
    _, api = schemas
    for n in _nodes(api):
        assert not isinstance(n.get("type"), list), n            # no type arrays
        assert "oneOf" not in n and "not" not in n
        if "anyOf" in n:
            assert "type" not in n and "properties" not in n     # anyOf may not sit next to type
        if n.get("type") == "object":
            assert n.get("additionalProperties") is False
        if "enum" in n:
            t = n.get("type")
            assert all(v is None or (t == "string" and isinstance(v, str)) or t is None for v in n["enum"]), n
        assert n.get("minItems", 0) <= 1
    assert "$schema" not in api


def test_union_count_is_within_the_api_limit(schemas):
    original, api = schemas
    assert count_unions(original) == 25          # 23 the API reported, + the two received-stamp fields
    assert count_unions(api) <= MAX_UNIONS == 16


def _to_api(value, node, defs):
    """What the API returns for a reading: null becomes "" where the sent schema has a plain string."""
    if "$ref" in node:
        node = defs[node["$ref"].split("/")[-1]]
    if value is None and node.get("type") == "string":
        return ""
    if isinstance(value, dict):
        return {k: _to_api(v, node["properties"][k], defs) for k, v in value.items()}
    if isinstance(value, list):
        return [_to_api(v, node["items"], defs) for v in value]
    return value


def test_same_meaning(schemas, reading):
    original, api = schemas
    good = json.loads(json.dumps(reading))
    jsonschema.validate(good, original)
    assert from_api_result(good, original) == good
    nulls = copy.deepcopy(good)
    nulls["tributes"][0]["source"] = None
    nulls["tributes"][0]["printed_label"] = None
    nulls["address"]["street"] = None
    nulls["amount"]["value"] = None
    jsonschema.validate(nulls, original)
    reply = _to_api(nulls, api, api["$defs"])
    assert reply["address"]["street"] == "" and reply["amount"]["value"] is None
    jsonschema.validate(reply, api)                              # the API would accept this reply
    assert from_api_result(reply, original) == nulls             # and we get the original reading back
    bad = copy.deepcopy(good)
    bad["tributes"][0]["source"] = "made_up_source"
    for s in (original, api):
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(bad, s)


def test_empty_string_kept_where_null_is_not_allowed(cfg):
    schema = {"type": "object", "properties": {"a": {"type": "string"}, "b": {"type": ["string", "null"]}}}
    assert from_api_result({"a": "", "b": ""}, schema) == {"a": "", "b": None}


def test_large_png_is_sent_as_jpeg_small_png_unchanged(tmp_path):
    import base64
    import cv2
    import numpy as np
    from donation_intake.backends.anthropic_api import MAX_IMAGE_BYTES, image_payload

    rng = np.random.default_rng(0)
    noisy = rng.integers(0, 255, size=(2267, 1700, 3), dtype=np.uint8)     # a worst case for PNG size
    big = tmp_path / "page1_full.png"
    cv2.imwrite(str(big), noisy)
    assert big.stat().st_size > MAX_IMAGE_BYTES
    media, data = image_payload(big)
    assert media == "image/jpeg" and len(base64.b64decode(data)) <= MAX_IMAGE_BYTES

    small = tmp_path / "small.png"
    cv2.imwrite(str(small), np.full((200, 200, 3), 255, np.uint8))
    media, data = image_payload(small)
    assert media == "image/png" and base64.b64decode(data) == small.read_bytes()


def test_extract_builds_a_valid_request_and_reads_the_reply(tmp_path, cfg, reading):
    """Whole API reader with a fake client: request shape, schema conversion, reply parsing."""
    import types

    import cv2
    import numpy as np
    from donation_intake.backends.anthropic_api import AnthropicAPIBackend

    cv2.imwrite(str(tmp_path / "page1_full.png"), np.full((300, 200, 3), 255, np.uint8))
    seen = {}

    class Stream:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get_final_message(self):
            return types.SimpleNamespace(
                stop_reason="end_turn", model="claude-opus-5-5",
                content=[types.SimpleNamespace(type="thinking"), types.SimpleNamespace(type="text", text=reply)],
                usage=types.SimpleNamespace(input_tokens=10, output_tokens=5, cache_read_input_tokens=0,
                                            cache_creation_input_tokens=0))

    def stream(**kwargs):
        seen.update(kwargs)
        return Stream()

    reply = json.dumps(_to_api(reading, api_schema(cfg.schema), api_schema(cfg.schema)["$defs"]))
    assert '""' in reply                                           # the fake reply uses the placeholder
    b = AnthropicAPIBackend()
    b._client = types.SimpleNamespace(beta=types.SimpleNamespace(messages=types.SimpleNamespace(stream=stream)))
    r = b.extract(tmp_path, ["page1_full.png"], "system", cfg.schema, "claude-opus-5-5", "high")
    assert r.data == reading and r.usage.input_tokens == 10
    sent_schema = seen["output_config"]["format"]["schema"]
    assert '"type": ["' not in json.dumps(sent_schema)            # converted, no type arrays
    assert count_unions(sent_schema) <= MAX_UNIONS
    assert seen["output_config"]["effort"] == "high" and seen["thinking"] == {"type": "adaptive"}
    img = [c for c in seen["messages"][0]["content"] if c["type"] == "image"][0]
    assert img["source"]["media_type"] == "image/png"
