"""The OpenAI-compatible adapter (Ollama / Gemini / Groq / OpenRouter) is tested against a real local HTTP server."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.config import settings
from app.services import llm, repair

STATE = {"calls": 0, "auth": None, "reply": "", "fail_first": 0, "last_body": None, "error": None}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        STATE["calls"] += 1
        STATE["auth"] = self.headers.get("Authorization")
        STATE["last_body"] = body
        if STATE["error"]:
            out = STATE["error"][1].encode()
            self.send_response(STATE["error"][0])
            self.end_headers()
            self.wfile.write(out)
            return
        if STATE["calls"] <= STATE["fail_first"]:
            self.send_response(429)
            self.send_header("Retry-After", "0")
            self.end_headers()
            return
        out = json.dumps({"choices": [{"message": {"content": STATE["reply"]}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(out)


@pytest.fixture()
def server(monkeypatch):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    STATE.update(calls=0, auth=None, reply="", fail_first=0, last_body=None, error=None)
    monkeypatch.setattr(settings, "LLM_PROVIDER", "openai")
    monkeypatch.setattr(settings, "LLM_BASE_URL", f"http://127.0.0.1:{srv.server_port}/v1")
    monkeypatch.setattr(settings, "LLM_API_KEY", "free-key")
    yield STATE
    srv.shutdown()


def ask():
    return llm._client().messages.create(model="m", max_tokens=10, system="s",
                                         messages=[{"role": "user", "content": "x"}])


def test_configured_rules(monkeypatch):
    monkeypatch.setattr(settings, "LLM_PROVIDER", "openai")
    monkeypatch.setattr(settings, "LLM_BASE_URL", "")
    assert not llm.llm_configured()
    monkeypatch.setattr(settings, "LLM_BASE_URL", "http://localhost:11434/v1")
    assert llm.llm_configured()                       # Ollama needs no key
    monkeypatch.setattr(settings, "LLM_PROVIDER", "anthropic")
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "")
    assert not llm.llm_configured()
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "k")
    assert llm.llm_configured()


def test_adapter_sends_key_and_strips_think_blocks(server):
    server["reply"] = "<think>secret reasoning</think>hello"
    msg = llm._client().messages.create(model="m", max_tokens=10, system="sys",
                                        messages=[{"role": "user", "content": "hi"}])
    assert msg.content[0].type == "text" and msg.content[0].text == "hello"
    assert server["auth"] == "Bearer free-key"
    assert server["last_body"]["messages"][0] == {"role": "system", "content": "sys"}


def test_adapter_retries_rate_limits(server):
    server["reply"] = "ok"
    server["fail_first"] = 2
    assert ask().content[0].text == "ok" and server["calls"] == 3


def test_provider_error_message_is_shown(server):
    server["error"] = (404, '[{"error": {"code": 404, "message": "models/nope is not found"}}]')
    with pytest.raises(RuntimeError) as e:
        ask()
    assert "404" in str(e.value) and "models/nope is not found" in str(e.value)


def test_empty_reply_gives_a_helpful_error(server):
    server["reply"] = "<think>only thinking</think>"
    with pytest.raises(RuntimeError, match="LLM_REASONING_EFFORT"):
        ask()


def test_reasoning_effort_only_sent_when_set(server, monkeypatch):
    server["reply"] = "ok"
    ask()
    assert "reasoning_effort" not in server["last_body"]
    monkeypatch.setattr(settings, "LLM_REASONING_EFFORT", "low")
    ask()
    assert server["last_body"]["reasoning_effort"] == "low"


def test_explanations_work_through_the_adapter(server):
    server["reply"] = '[{"id": 1, "explanation": "e", "root_cause": "r"}]'
    bugs = [{"id": 1, "line": 2, "category": "Logic", "description": "d", "rule": "r"}]
    assert set(llm.explain_file("f.py", "x = 1\n", bugs)) == {1}


def test_repair_works_through_the_adapter(server):
    server["reply"] = "<summary>fix</summary>\n<fixed_file>\ndef f(a):\n    return a\n</fixed_file>"
    r = repair.propose_patch("f.py", "def f(a):\n    return a / 0\n", [{"line": 2, "category": "Logic"}])
    assert r["status"] == "Proposed" and "a / 0" not in r["patched"]