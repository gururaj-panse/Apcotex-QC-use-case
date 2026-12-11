"""Exercise the real OpenAI SDK against a local mock transport, never the live API."""

import json

import httpx2
import pytest
from openai import OpenAI

from app.core.config import settings
from app.modules.cases.schemas import RcaOutput
from app.modules.knowledge import llm


def install_transport(monkeypatch, handler):
    monkeypatch.setattr(
        llm,
        "client",
        lambda: OpenAI(
            api_key="test-only-not-a-key",
            max_retries=0,
            http_client=httpx2.Client(transport=httpx2.MockTransport(handler)),
        ),
    )


def test_openai_sdk_embeddings_and_structured_generation(monkeypatch):
    calls = []
    output = {
        "analysis": "Synthetic analysis",
        "preliminary": "Test containment",
        "causes": [
            {
                "group": "Method",
                "description": "Test hypothesis",
                "outflow": "Test gap",
                "evidence_refs": ["test-source"],
                "verification_test": "Test verification",
            }
        ],
        "whys": ["Test hypothesis"] * 5,
        "occurrence": "Test occurrence",
        "escape": "Test escape",
        "recommendations": ["Test recommendation"],
        "assessment": {
            "status": "Probable cause identified",
            "probable_cause": "Test hypothesis",
            "supporting_findings": ["Synthetic observation"],
            "evidence_refs": ["test-source"],
            "confidence": "Medium",
            "confidence_basis": "Synthetic evidence only",
            "missing_evidence": ["Human verification"],
        },
    }

    def handler(request):
        body = json.loads(request.content)
        calls.append(request.url.path)
        if request.url.path.endswith("/embeddings"):
            assert body["dimensions"] == 2 and body["encoding_format"] == "float"
            return httpx2.Response(
                200,
                json={
                    "object": "list",
                    "model": "test-embedding",
                    "data": [
                        {"object": "embedding", "index": 1, "embedding": [0.0, 1.0]},
                        {"object": "embedding", "index": 0, "embedding": [1.0, 0.0]},
                    ],
                    "usage": {"prompt_tokens": 2, "total_tokens": 2},
                },
            )
        assert body["text"]["format"]["strict"] is True
        assert body["text"]["format"]["schema"]["additionalProperties"] is False
        if request.url.path.endswith("/input_tokens"):
            return httpx2.Response(
                200, json={"object": "response.input_tokens", "input_tokens": 100}
            )
        assert request.url.path.endswith("/responses")
        assert body["store"] is False and body["reasoning"]["effort"] == "low"
        assert json.loads(body["input"])["task"] == "rca"
        return httpx2.Response(
            200,
            json={
                "id": "resp_test_only",
                "object": "response",
                "created_at": 1,
                "model": "gpt-6-luna",
                "status": "completed",
                "output": [
                    {
                        "type": "message",
                        "id": "msg_test",
                        "role": "assistant",
                        "status": "completed",
                        "content": [
                            {"type": "output_text", "text": json.dumps(output), "annotations": []}
                        ],
                    }
                ],
                "usage": {"input_tokens": 100, "output_tokens": 50, "total_tokens": 150},
            },
        )

    monkeypatch.setattr(settings, "embedding_dimensions", 2)
    monkeypatch.setattr(settings, "openai_reasoning_effort", "low")
    install_transport(monkeypatch, handler)
    assert llm.embed(["test A", "test B"]) == [[1.0, 0.0], [0.0, 1.0]]
    result, usage = llm.generate("rca", {"id": "SYNTHETIC"}, RcaOutput, "gpt-6-luna")
    assert result == output and usage["total_tokens"] == 150
    assert usage["response_id"] == "resp_test_only"
    assert len(calls) == 3


def test_comparison_table_encoding_preserves_every_value_and_original_context():
    from copy import deepcopy

    context = {
        "numerical_findings": [
            {
                "rows": [
                    {
                        "parameter": "pH",
                        "complaint": {"value": "9.10", "sheet": "Complaint"},
                        "reference": {"value": "8.78", "sheet": "OK"},
                        "difference": "0.32",
                    },
                    {
                        "parameter": "Flow",
                        "complaint": {"value": "2", "count": 1440},
                        "reference": None,
                        "notes": ["Missing reference"],
                    },
                ]
            }
        ]
    }
    original = deepcopy(context)
    encoded = llm.prompt_context(context)["numerical_findings"][0]
    restored = [dict(zip(encoded["columns"], values, strict=True)) for values in encoded["rows"]]
    for row in restored:
        for side in ("complaint", "reference"):
            if row[side] is not None:
                row[side] = dict(zip(encoded["measurement_columns"], row[side], strict=True))
    assert restored[0]["complaint"]["value"] == "9.10"
    assert restored[0]["reference"]["sheet"] == "OK"
    assert restored[1]["complaint"]["count"] == 1440
    assert restored[1]["reference"] is None
    assert restored[1]["notes"] == ["Missing reference"]
    assert context == original


def test_token_limit_stops_generation(monkeypatch):
    def handler(request):
        assert request.url.path.endswith("/input_tokens")
        return httpx2.Response(
            200,
            json={
                "object": "response.input_tokens",
                "input_tokens": settings.context_token_limit + 1,
            },
        )

    install_transport(monkeypatch, handler)
    with pytest.raises(ValueError, match="CONTEXT_TOKEN_LIMIT_EXCEEDED"):
        llm.generate("rca", {}, RcaOutput, "gpt-6-luna")
