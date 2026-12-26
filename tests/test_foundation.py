import json

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError

from app.config import Settings
from app.main import create_app

URL = "/api/v1/model/check"
FAKE_KEY = "fake-only-for-tests"


def local_client(handler, key=FAKE_KEY):
    settings = Settings(
        _env_file=None,
        deepseek_api_key=SecretStr(key),
        log_to_file=False,
        log_level="INFO",
        deepseek_model="deepseek-flash",
    )
    return TestClient(create_app(settings, transport=httpx.MockTransport(handler)))


def test_health_and_confirmation_do_not_call_model():
    calls = []
    with local_client(calls.append) as client:
        assert client.get("/").status_code == 200
        assert client.get("/health").json()["key_configured"] is True
        assert client.post(URL, json={"confirm": False}).status_code == 400
        for invalid in [{}, {"confirm": "true"}, {"confirm": 1}]:
            assert client.post(URL, json=invalid).status_code == 422
    assert not calls


def test_missing_key():
    calls = []
    with local_client(calls.append, "") as client:
        assert client.get("/health").json()["key_configured"] is False
        r = client.post(URL, json={"confirm": True})
        assert r.status_code == 503
        assert r.json()["code"] == "model_not_configured"
    assert not calls


def test_complete_graph(capsys):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, json={"choices": [{"message": {"content": " PONG\n"}}]})

    with local_client(handler) as client:
        r = client.post(URL, json={"confirm": True})
        assert r.status_code == 200
        assert r.json()["verified"] is True
        assert r.headers["X-Request-ID"] == r.json()["request_id"]
    assert len(calls) == 1
    assert str(calls[0].url) == "https://api.deepseek.com/chat/completions"
    assert calls[0].headers["Authorization"] == "Bearer " + FAKE_KEY
    assert json.loads(calls[0].content)["max_tokens"] == 16
    logs = capsys.readouterr().err
    assert r.json()["request_id"] in logs
    assert FAKE_KEY not in logs + r.text
    assert "PONG" not in logs


@pytest.mark.parametrize(
    "upstream,status,code",
    [
        (401, 502, "model_auth_failed"),
        (403, 502, "model_auth_failed"),
        (402, 503, "model_insufficient_balance"),
        (429, 503, "model_rate_limited"),
        (500, 502, "model_upstream_error"),
        (200, 502, "model_invalid_response"),
        ("timeout", 504, "model_timeout"),
        ("offline", 502, "model_unreachable"),
        ("wrong", 502, "model_unexpected_reply"),
        ("empty", 502, "model_empty_response"),
    ],
)
def test_failure_is_sanitized(upstream, status, code, capsys):
    def handler(request):
        if upstream == "timeout":
            raise httpx.ReadTimeout(FAKE_KEY)
        if upstream == "offline":
            raise httpx.ConnectError(FAKE_KEY)
        if upstream in ("wrong", "empty"):
            return httpx.Response(
                200,
                json={
                    "choices": [{"message": {"content": FAKE_KEY if upstream == "wrong" else ""}}]
                },
            )
        return httpx.Response(upstream, text=FAKE_KEY)

    with local_client(handler) as client:
        r = client.post(URL, json={"confirm": True})
        assert r.status_code == status
        assert r.json() == {"code": code, "request_id": r.headers["X-Request-ID"]}
    assert FAKE_KEY not in r.text + capsys.readouterr().err


def test_configuration(monkeypatch, tmp_path):
    f = tmp_path / ".env"
    f.write_text("DEEPSEEK_MODEL=example\n", encoding="utf-8")
    monkeypatch.setenv("DEEPSEEK_MODEL", "override")
    monkeypatch.setenv("DEEPSEEK_API_KEY", FAKE_KEY)
    s = Settings(_env_file=f)
    assert s.deepseek_model == "override"
    assert FAKE_KEY not in repr(s) + s.model_dump_json()
    with pytest.raises(ValidationError):
        Settings(model_timeout_seconds=0)
