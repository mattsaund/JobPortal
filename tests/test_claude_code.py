"""Claude Code as the AI (ai/client.py _ClaudeCodeWire), for people who test JobPortal on their own Claude plan. It's
listed only when JOBPORTAL_CLAUDE_CODE is 1. A stand-in program (fixtures/fake_claude.py) plays Claude Code, so nothing
here reaches Anthropic or uses anyone's plan."""
import asyncio
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from jobportal.ai import client as ai, providers
from jobportal.ai.provider_list import CLAUDE_CODE
from jobportal.core import bus, db, osutil

ROOT = Path(__file__).parents[1]
FAKE = Path(__file__).parent / "fixtures" / "fake_claude.py"
SCHEMA = {"type": "object", "properties": {"score": {"type": "integer"}}, "required": ["score"]}
USED = {"input_tokens": 10, "output_tokens": 5, "cache_creation_input_tokens": 100, "cache_read_input_tokens": 0}


def ok(output: dict, **more) -> dict:
    """A run that ends with `output` as its result."""
    return {"result": {"subtype": "success", "is_error": False, "structured_output": output, "result": json.dumps(output),
                       "usage": USED}, **more}


def failed(text: str, **more) -> dict:
    """A run whose result is an error that says `text`."""
    return {"result": {"subtype": "error_during_execution", "is_error": True, "result": text, "usage": USED}, **more}


def score(web: bool = False) -> dict:
    """One small AI task, run through ai.run()."""
    return asyncio.run(ai.run("Score this job.", system="You score jobs.", schema=SCHEMA, stage="triage", purpose="triage", web=web))


@pytest.fixture
def claude(monkeypatch, tmp_path):
    """Claude Code turned on, in use, and played by the stand-in. Call it with the runs to play back. It returns a function
    that lists each start of the program, as fixtures/fake_claude.py recorded it."""
    monkeypatch.setitem(providers.PROVIDERS, "claude_code", CLAUDE_CODE)
    monkeypatch.setattr(osutil, "claude_command", lambda: [sys.executable, str(FAKE)])
    providers.set_provider("claude_code")
    ai.reset_provider_state()
    spec, record = tmp_path / "spec.json", tmp_path / "record.jsonl"

    def play(*runs):
        spec.write_text(json.dumps({"runs": list(runs), "record": str(record)}), encoding="utf-8")
        monkeypatch.setenv("FAKE_CLAUDE", str(spec))
        return lambda: [json.loads(line) for line in record.read_text(encoding="utf-8").splitlines()] if record.exists() else []
    return play


def test_claude_code_is_listed_only_when_turned_on():
    assert "claude_code" not in providers.PROVIDERS
    check = "from jobportal.ai.provider_list import PROVIDERS; print('claude_code' in PROVIDERS)"
    for value, listed in (("1", "True"), ("", "False")):
        env = {**os.environ, "JOBPORTAL_CLAUDE_CODE": value}
        out = subprocess.run([sys.executable, "-c", check], env=env, cwd=ROOT, capture_output=True, text=True, check=True)
        assert out.stdout.strip() == listed


def test_a_task_runs_on_the_plan_and_apart_from_the_users_setup(claude, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-0000")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "test-token")
    started = claude(ok({"score": 7}))
    out = score()
    assert out["score"] == 7 and out["_tokens"] == 115 and out["_tools"] == {"searches": 0, "pages": 0}
    [run] = started()
    args = run["args"]
    assert args[args.index("--model") + 1] == "sonnet" and args[args.index("--effort") + 1] == "low"  # triage's effort
    assert {"-p", "--safe-mode", "--no-session-persistence", "--strict-mcp-config"} <= set(args)
    assert args[args.index("--permission-mode") + 1] == "dontAsk" and args[args.index("--tools") + 1] == ""
    assert "--allowedTools" not in args and json.loads(args[args.index("--json-schema") + 1]) == SCHEMA
    assert run["stdin"] == "Score this job." and run["system"] == "You score jobs."
    assert not run["api_key"] and not run["auth_token"]  # the plan's sign-in, never a key
    assert Path(run["cwd"]).name == "claude-code" and not list(Path(run["cwd"]).glob("system-*"))  # the prompt file is gone
    row = db.one("SELECT purpose, model, effort, tokens, ok FROM ai_calls")
    assert row == {"purpose": "triage", "model": "sonnet", "effort": "low", "tokens": 115, "ok": 1}


def test_a_web_task_gets_only_the_web_tools_and_shows_what_they_do(claude, monkeypatch):
    started = claude(ok({"score": 3}, tools=[["WebSearch", {"query": "example jobs"}], ["WebFetch", {"url": "https://example.com/jobs"}]]))
    sent = []
    monkeypatch.setattr(bus, "publish", lambda kind, data: sent.append((kind, data)))
    assert score(web=True)["_tools"] == {"searches": 1, "pages": 1}
    [run] = started()
    args = run["args"]
    assert args[args.index("--tools") + 1] == args[args.index("--allowedTools") + 1] == "WebSearch,WebFetch"
    assert run["system"].startswith("You score jobs.\n\nWEB TOOLS: WebSearch searches the web")
    assert [data["msg"] for kind, data in sent if kind == "log"] == ["search: example jobs", "read: https://example.com/jobs"]


def test_a_result_that_misses_the_schema_is_asked_for_again(claude):
    started = claude(ok({"points": 4}), ok({"score": 4}))
    assert score()["score"] == 4
    first, second = started()
    assert first["stdin"] == "Score this job."
    assert second["stdin"].startswith("Score this job.\n\n") and "Missing required fields: score." in second["stdin"]
    assert db.one("SELECT tokens FROM ai_calls")["tokens"] == 230  # both runs count


def test_new_work_waits_near_the_plans_limits(claude):
    soon = time.time() + 3600
    claude(ok({"score": 1}, rate={"status": "allowed_warning", "unifiedWindows": {
        "five_hour": {"utilization": 0.95, "resetsAt": soon}, "seven_day": {"utilization": 0.5, "resetsAt": soon}}}))
    score()
    assert ai.plan_used() == {"five_hour": 0.95, "seven_day": 0.5} and ai.usage()["plan"] == ai.plan_used()
    assert ai.usage_high() and ai.usage()["capped"]
    ai._plan["five_hour"]["resets"] = time.time() - 1  # the 5-hour window starts over
    assert ai.plan_used() == {"seven_day": 0.5} and not ai.usage_high()
    providers.set_provider("")
    assert ai.plan_used() == {}  # only Claude Code reports a plan


@pytest.mark.parametrize("run, error, text", [
    (failed("You've hit your limit, resets 3pm"), ai.UsageLimitError, "usage limit is reached"),
    (failed("Request refused", rate={"status": "rejected", "unifiedWindows": {}}), ai.UsageLimitError, "usage limit is reached"),
    (failed("Not logged in. Please run /login"), ai.NotSignedIn, "isn't signed in"),
    ({"stderr": "Please log in first", "exit": 1}, ai.NotSignedIn, "isn't signed in"),
    (failed("Something broke"), ai.AIError, "Claude Code: Something broke"),
    ({"stderr": "boom", "exit": 2}, ai.AIError, "stopped without a result: boom"),
])
def test_claude_code_errors(claude, run, error, text):
    claude(run)
    with pytest.raises(error, match=text):
        score()
    assert ai.usage_high() == (error is ai.UsageLimitError)
    assert db.one("SELECT ok FROM ai_calls")["ok"] == 0


def test_without_claude_code_installed(monkeypatch):
    monkeypatch.setitem(providers.PROVIDERS, "claude_code", CLAUDE_CODE)
    monkeypatch.setattr(osutil, "claude_command", lambda: None)
    providers.set_provider("claude_code")
    assert ai.setup_problem() == providers.CLAUDE_CODE_MISSING
    with pytest.raises(ai.AIError, match="Install Claude Code"):
        score()


def test_connecting_claude_code_checks_its_sign_in(claude):
    from jobportal.web.server import app
    providers.set_provider("")
    started = claude(failed("Not logged in. Please run /login"))
    with TestClient(app) as client:
        row = {p["id"]: p for p in client.get("/api/ai/providers").json()["providers"]}["claude_code"]
        assert row["plan"] and row["group"] == "local" and row["needs_key"] is False
        refused = client.put("/api/ai/key", json={"provider": "claude_code"})
        assert refused.status_code == 401 and "isn't signed in" in refused.json()["detail"] and providers.current() == ""
        claude(ok({"ok": True}))
        done = client.put("/api/ai/key", json={"provider": "claude_code"}).json()
    assert done["ready"] and done["provider"] == "claude_code" and done["models"] == ai.CLAUDE_CODE_MODELS
    assert len(started()) == 2 and providers.get_key("claude_code") == ""
