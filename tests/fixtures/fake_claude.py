"""Stands in for Claude Code (`claude -p`) in tests/test_claude_code.py, so no test reaches Anthropic.

FAKE_CLAUDE names a JSON file: {"runs": [...], "record": path}. Each start plays the next run (the last one repeats) and
adds one line to the record file: its arguments, the prompt it got on stdin, the system prompt file's text, the folder it
started in, and whether an API key or auth token reached it. A run holds the events to print in Claude Code's stream-json
format: "tools" ([name, input] pairs), "rate" (a rate_limit_info), "result" (the result event's fields), plus "stderr"
and "exit"."""
import json
import os
import sys
from pathlib import Path

spec_path = Path(os.environ["FAKE_CLAUDE"])
spec = json.loads(spec_path.read_text(encoding="utf-8"))
counter = spec_path.with_suffix(".count")
started = int(counter.read_text(encoding="utf-8")) if counter.exists() else 0
counter.write_text(str(started + 1), encoding="utf-8")
run = spec["runs"][min(started, len(spec["runs"]) - 1)]

args = sys.argv[1:]
system_file = Path(args[args.index("--system-prompt-file") + 1])
record = {"args": args, "stdin": sys.stdin.buffer.read().decode("utf-8"), "system": system_file.read_text(encoding="utf-8"),
          "cwd": os.getcwd(), "api_key": "ANTHROPIC_API_KEY" in os.environ, "auth_token": "ANTHROPIC_AUTH_TOKEN" in os.environ}
with open(spec["record"], "a", encoding="utf-8") as f:
    f.write(json.dumps(record) + "\n")


def emit(event: dict) -> None:
    print(json.dumps(event), flush=True)


emit({"type": "system", "subtype": "init", "apiKeySource": "none"})
for name, tool_input in run.get("tools", []):
    emit({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name, "input": tool_input}]}})
if run.get("rate"):
    emit({"type": "rate_limit_event", "rate_limit_info": run["rate"]})
if "result" in run:
    emit({"type": "result", **run["result"]})
sys.stderr.write(run.get("stderr", ""))
sys.exit(run.get("exit", 0))
