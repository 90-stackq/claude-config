#!/usr/bin/env python3
"""Merge subagent telemetry lines (from log_run.py) into one object per agent."""
import argparse
import glob
import json
import os
import sys

VERDICTS = ("pass", "rework", "fail", "partial", "misuse")


def die(msg, code=1):
    print(msg, file=sys.stderr)
    sys.exit(code)


def first(*vals):
    for v in vals:
        if v is not None:
            return v
    return None


def merge(lines):
    agents = {}
    for e in lines:
        if isinstance(e, dict) and e.get("agent_id"):
            agents.setdefault(e["agent_id"], []).append(e)
    out = []
    for aid, es in agents.items():
        launch = next((e for e in es if e.get("kind") == "launch"), {})
        stops = [e for e in es if e.get("kind") == "stop"]
        last = stops[-1] if stops else {}
        durs = [s["duration_ms"] for s in stops if s.get("duration_ms") is not None]
        runs = len(stops)
        if runs == 0 and launch.get("total_tokens") is not None:
            runs = 1
        sess = first(launch.get("session"), last.get("session")) or ""
        out.append({
            "session": sess[:8],
            "agent_id": aid,
            "description": launch.get("description"),
            "subagent_type": first(launch.get("subagent_type"), last.get("agent_type")),
            "model": first(last.get("model"), launch.get("resolved_model"), launch.get("model_requested")),
            "effort": first(launch.get("effort_requested"), last.get("effort")),
            "background": launch.get("background"),
            "launched_at": first(launch.get("ts"), stops[0].get("ts") if stops else None),
            "runs": runs,
            "subagent_tokens": first(last.get("subagent_tokens"), launch.get("total_tokens")),
            "tool_uses": first(last.get("tool_uses"), launch.get("tool_uses")),
            "duration_ms": sum(durs) if durs else launch.get("duration_ms"),
            "status": last.get("status"),
            "security_warning": False,
            "verdict": None,
            "note": None,
            "report_head": last.get("report_head"),
            "prompt_chars": launch.get("prompt_chars"),
        })
    out.sort(key=lambda r: r["launched_at"] or "")
    return out


def apply_verdicts(runs, spec):
    for key, v in spec.items():
        hits = [r for r in runs if r["agent_id"].startswith(key)]
        if len(hits) != 1:
            why = "matches no agent" if not hits else "is ambiguous"
            die("verdict key %r %s" % (key, why), 2)
        if not isinstance(v, dict) or v.get("verdict") not in VERDICTS:
            die("verdict key %r has invalid verdict (want one of %s)" % (key, ", ".join(VERDICTS)), 2)
        r = hits[0]
        r["verdict"] = v["verdict"]
        r["note"] = v.get("note")
        r["security_warning"] = bool(v.get("security_warning", False))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir")
    ap.add_argument("--session")
    ap.add_argument("--verdicts")
    ap.add_argument("-o", "--out")
    a = ap.parse_args(argv)
    d = a.dir or os.environ.get("CLAUDE_TELEMETRY_DIR") or os.path.expanduser("~/.claude/telemetry")
    if a.session:
        path = os.path.join(d, a.session + ".jsonl")
        if not os.path.isfile(path):
            die("no telemetry file: %s" % path)
    else:
        files = glob.glob(os.path.join(d, "*.jsonl"))
        if not files:
            die("no telemetry files in %s" % d)
        path = max(files, key=os.path.getmtime)
    lines = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for ln in f:
            try:
                lines.append(json.loads(ln))
            except Exception:
                pass
    runs = merge(lines)
    if not runs:
        die("no agent runs in %s" % path)
    if a.verdicts:
        s = a.verdicts
        try:
            if s.startswith("@"):
                with open(s[1:], encoding="utf-8") as f:
                    s = f.read()
            spec = json.loads(s)
            if not isinstance(spec, dict):
                raise ValueError("not an object")
        except Exception as ex:
            die("bad --verdicts: %s" % ex, 2)
        apply_verdicts(runs, spec)
    out = a.out
    if not out:
        stamps = [e["ts"] for e in lines if isinstance(e, dict) and isinstance(e.get("ts"), str)]
        day = min(stamps)[:10] if stamps else "unknown"
        out = "runs-%s-%s.jsonl" % (day, runs[0]["session"])
    with open(out, "w", encoding="utf-8") as f:
        for r in runs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(os.path.abspath(out))
    for r in runs:
        print("%-8s %-16s %-20s %8s %2s %-8s %s" % (
            r["agent_id"][:8], r["subagent_type"] or "-", r["model"] or "-",
            r["subagent_tokens"] if r["subagent_tokens"] is not None else "-",
            r["runs"], r["status"] or "-", r["verdict"] or "-"))
    missing = [r["agent_id"][:8] for r in runs if not r["verdict"]]
    print("no verdict: " + (", ".join(missing) if missing else "none"))


if __name__ == "__main__":
    main()
