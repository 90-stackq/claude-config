#!/usr/bin/env python3
"""Claude Code hook: log subagent launches/stops to a per-session JSONL file.

Registered for PostToolUse (Agent/Task tools) and SubagentStop.
Always exits 0 and prints nothing.
"""
import json
import os
import re
import sys
from datetime import datetime, timezone


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def parse_ts(s):
    if not isinstance(s, str):
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def _is_plain_prompt(content):
    if isinstance(content, str):
        return True
    if isinstance(content, list):
        return not any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content)
    return False


def analyze_transcript(path):
    """Return (tokens, tool_uses, duration_ms); each None if not computable."""
    tokens = tool_uses = duration = None
    try:
        ids = set()
        last_usage = None
        last_ts = None
        prompt_ts = None
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    e = json.loads(line)
                except Exception:
                    continue
                if not isinstance(e, dict):
                    continue
                ts = parse_ts(e.get("timestamp"))
                if ts is not None:
                    last_ts = ts
                msg = e.get("message") if isinstance(e.get("message"), dict) else {}
                if e.get("type") == "assistant":
                    u = msg.get("usage")
                    if isinstance(u, dict):
                        last_usage = u
                    c = msg.get("content")
                    if isinstance(c, list):
                        for b in c:
                            if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("id"):
                                ids.add(b["id"])
                elif e.get("type") == "user":
                    if ts is not None and _is_plain_prompt(msg.get("content")):
                        prompt_ts = ts
        if last_usage is not None:
            tokens = sum(int(last_usage.get(k) or 0) for k in (
                "input_tokens", "cache_creation_input_tokens",
                "cache_read_input_tokens", "output_tokens"))
        tool_uses = len(ids)
        if prompt_ts is not None and last_ts is not None and last_ts >= prompt_ts:
            duration = int(round((last_ts - prompt_ts) * 1000))
    except Exception:
        pass
    return tokens, tool_uses, duration


def parse_status(text):
    if not isinstance(text, str):
        return None
    m = re.search(r"STATUS\s*(?::|\()\s*\**\s*(DONE|BLOCKED|PARTIAL)\b", text[:300], re.I)
    return m.group(1).upper() if m else None


def _int(v):
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def build_record(d):
    ev = d.get("hook_event_name")
    session = d.get("session_id")
    if ev == "PostToolUse":
        if d.get("tool_name") not in ("Agent", "Task"):
            return None
        ti = d.get("tool_input") or {}
        tr = d.get("tool_response")
        if not isinstance(tr, dict):
            tr = {}
        aid = tr.get("agentId") or tr.get("agent_id")
        if not aid:
            return None
        rec = {
            "kind": "launch", "ts": now_iso(), "session": session, "agent_id": aid,
            "description": ti.get("description"),
            "subagent_type": ti.get("subagent_type") or tr.get("agentType"),
            "model_requested": ti.get("model") or None,
            "effort_requested": ti.get("effort") or None,
            "background": bool(ti.get("run_in_background")),
            "prompt_chars": len(ti.get("prompt") or ""),
        }
        if tr.get("totalTokens") is not None:
            rec["total_tokens"] = tr.get("totalTokens")
            rec["tool_uses"] = tr.get("totalToolUseCount")
            rec["duration_ms"] = tr.get("totalDurationMs")
            rec["resolved_model"] = tr.get("resolvedModel")
        return rec
    if ev == "SubagentStop":
        aid = d.get("agent_id")
        if not aid:
            return None
        eff = d.get("effort")
        eff = eff.get("level") if isinstance(eff, dict) else (eff if isinstance(eff, str) else None)
        msg = d.get("last_assistant_message")
        msg = msg if isinstance(msg, str) else ""
        tokens = tools = dur = None
        path = d.get("agent_transcript_path")
        if isinstance(path, str) and path:
            tokens, tools, dur = analyze_transcript(path)
        return {
            "kind": "stop", "ts": now_iso(), "session": session, "agent_id": aid,
            "agent_type": d.get("agent_type"), "model": d.get("model"), "effort": eff,
            "subagent_tokens": tokens, "tool_uses": tools, "duration_ms": dur,
            "status": parse_status(msg),
            "report_head": msg[:160].replace("\r", " ").replace("\n", " "),
        }
    return None


def main():
    try:
        d = json.loads(sys.stdin.read())
        if not isinstance(d, dict):
            return
        rec = build_record(d)
        session = d.get("session_id")
        if not rec or not isinstance(session, str) or not re.fullmatch(r"[\w.-]+", session):
            return
        base = os.environ.get("CLAUDE_TELEMETRY_DIR") or os.path.expanduser("~/.claude/telemetry")
        os.makedirs(base, exist_ok=True)
        with open(os.path.join(base, session + ".jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except BaseException:
        pass


if __name__ == "__main__":
    main()
    sys.exit(0)
