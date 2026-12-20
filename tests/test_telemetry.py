import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG = os.path.join(ROOT, "hooks", "log_run.py")
COLLECT = os.path.join(ROOT, "hooks", "collect_runs.py")
FIX = os.path.join(ROOT, "tests", "fixtures")
RUN1 = os.path.join(FIX, "agent-run1.jsonl")
RUN2 = os.path.join(FIX, "agent-run2.jsonl")
# Set CLAUDE_REAL_TRANSCRIPT to a real subagent transcript to cross-check the parser against live data.
REAL = os.environ.get("CLAUDE_REAL_TRANSCRIPT", "")
SESS = "0a1b2c3d-test-session"

sys.path.insert(0, os.path.join(ROOT, "hooks"))
import log_run  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.tdir = os.path.join(self._td.name, "tel")
        self.cwd = self._td.name
        self.addCleanup(self._td.cleanup)

    def hook(self, payload, raw=None):
        env = dict(os.environ, CLAUDE_TELEMETRY_DIR=self.tdir)
        p = subprocess.run([sys.executable, LOG], input=raw if raw is not None else json.dumps(payload),
                           capture_output=True, text=True, env=env)
        self.assertEqual(p.returncode, 0)
        self.assertEqual(p.stdout, "")
        return p

    def lines(self, session=SESS):
        with open(os.path.join(self.tdir, session + ".jsonl")) as f:
            return [json.loads(x) for x in f]

    def collect(self, *args):
        return subprocess.run([sys.executable, COLLECT, "--dir", self.tdir, *args],
                              capture_output=True, text=True, cwd=self.cwd)

    def launch(self, aid, bg=False, totals=True, **ti):
        tool_input = {"description": "d", "prompt": "hello", "subagent_type": "haiku-coder",
                      "run_in_background": bg, **ti}
        if totals:
            tr = {"status": "completed", "agentId": aid, "agentType": "haiku-coder",
                  "resolvedModel": "claude-haiku-5-5", "totalDurationMs": 3802,
                  "totalTokens": 6281, "totalToolUseCount": 2}
        else:
            tr = {"status": "async_launched", "agent_id": aid}
        self.hook({"session_id": SESS, "hook_event_name": "PostToolUse", "tool_name": "Agent",
                   "tool_input": tool_input, "tool_response": tr})

    def stop(self, aid, path, msg="STATUS: DONE\n\nall good", **kw):
        d = {"session_id": SESS, "hook_event_name": "SubagentStop", "agent_id": aid,
             "agent_type": "haiku-coder", "model": "claude-haiku-5-5", "effort": {"level": "medium"},
             "agent_transcript_path": path, "last_assistant_message": msg}
        d.update(kw)
        self.hook(d)


class TestLogRun(Base):
    def test_foreground(self):
        self.launch("aaa111", model="haiku", effort="low")
        self.stop("aaa111", RUN1)
        l, s = self.lines()
        self.assertEqual(l["kind"], "launch")
        self.assertEqual((l["total_tokens"], l["tool_uses"], l["duration_ms"], l["resolved_model"]),
                         (6281, 2, 3802, "claude-haiku-5-5"))
        self.assertEqual((l["model_requested"], l["effort_requested"], l["background"], l["prompt_chars"]),
                         ("haiku", "low", False, 5))
        self.assertEqual(s["kind"], "stop")
        self.assertEqual(s["subagent_tokens"], 1140)
        self.assertEqual(s["tool_uses"], 2)
        self.assertEqual(s["duration_ms"], 4000)
        self.assertEqual((s["status"], s["effort"]), ("DONE", "medium"))
        self.assertEqual(s["report_head"], "STATUS: DONE  all good")

    def test_background(self):
        self.launch("bbb222", bg=True, totals=False)
        self.stop("bbb222", RUN1, msg="STATUS (PARTIAL) x")
        l, s = self.lines()
        self.assertTrue(l["background"])
        self.assertNotIn("total_tokens", l)
        self.assertIsNone(l["model_requested"])
        self.assertEqual(s["status"], "PARTIAL")

    def test_missing_transcript(self):
        self.stop("ccc333", "/nonexistent/x.jsonl", msg="no status here")
        (s,) = self.lines()
        self.assertEqual((s["subagent_tokens"], s["tool_uses"], s["duration_ms"], s["status"]),
                         (None, None, None, None))
        self.stop("ddd444", None)
        self.assertEqual(len(self.lines()), 2)

    def test_garbage(self):
        for raw in ("not json", "", "[1,2]", '{"hook_event_name":"Other","session_id":"s"}'):
            self.hook(None, raw=raw)
        self.assertFalse(os.path.exists(self.tdir) and os.listdir(self.tdir))

    def test_launch_without_agent_id_skipped(self):
        self.hook({"session_id": SESS, "hook_event_name": "PostToolUse", "tool_name": "Agent",
                   "tool_input": {}, "tool_response": {"status": "x"}})
        self.hook({"session_id": SESS, "hook_event_name": "PostToolUse", "tool_name": "Bash",
                   "tool_input": {}, "tool_response": {"agentId": "z"}})
        self.assertFalse(os.path.exists(self.tdir) and os.listdir(self.tdir))

    def test_status_parsing(self):
        p = log_run.parse_status
        self.assertEqual(p("STATUS: DONE"), "DONE")
        self.assertEqual(p("status: blocked - why"), "BLOCKED")
        self.assertEqual(p("STATUS (partial)"), "PARTIAL")
        self.assertEqual(p("Summary\n\n**STATUS: DONE**"), "DONE")
        self.assertEqual(p("STATUS: **PARTIAL**"), "PARTIAL")
        self.assertIsNone(p("all done"))
        self.assertIsNone(p("STATUS: MAYBE"))
        self.assertIsNone(p(None))
        self.assertIsNone(p("x" * 400 + "STATUS: DONE"))

    @unittest.skipUnless(os.path.exists(REAL), "real transcript missing")
    def test_real_transcript(self):
        tokens, tools, dur = log_run.analyze_transcript(REAL)
        self.assertTrue(tokens and tokens > 0)
        self.assertIsInstance(tools, int)


class TestCollect(Base):
    def populate(self):
        self.launch("ace17bbb", model="haiku")
        self.stop("ace17bbb", RUN1)
        self.launch("ace99ccc", bg=True, totals=False)
        self.stop("ace99ccc", RUN1)
        self.stop("ace99ccc", RUN2, msg="STATUS: BLOCKED nope")  # resumed
        self.launch("fff00000")  # launch only, with totals

    def test_merge(self):
        self.populate()
        out = os.path.join(self.cwd, "o.jsonl")
        p = self.collect("-o", out)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stdout.splitlines()[0], out)
        self.assertIn("no verdict:", p.stdout.splitlines()[-1])
        with open(out) as f:
            rs = {r["agent_id"]: r for r in map(json.loads, f)}
        self.assertEqual(len(rs), 3)
        r = rs["ace99ccc"]
        self.assertEqual(r["runs"], 2)
        self.assertEqual(r["duration_ms"], 4000 + 5000)
        self.assertEqual(r["subagent_tokens"], 1160)
        self.assertEqual(r["status"], "BLOCKED")
        self.assertTrue(r["background"])
        self.assertEqual(r["session"], SESS[:8])
        self.assertEqual(set(r), {"session", "agent_id", "description", "subagent_type", "model", "effort",
                                  "background", "launched_at", "runs", "subagent_tokens", "tool_uses",
                                  "duration_ms", "status", "security_warning", "verdict", "note",
                                  "report_head", "prompt_chars"})
        self.assertFalse(r["security_warning"])
        self.assertEqual(rs["fff00000"]["runs"], 1)
        self.assertEqual(rs["fff00000"]["subagent_tokens"], 6281)
        self.assertEqual(rs["fff00000"]["model"], "claude-haiku-5-5")
        self.assertEqual(rs["ace17bbb"]["effort"], "medium")

    def test_default_name_and_latest_file(self):
        self.populate()
        p = self.collect()
        self.assertEqual(p.returncode, 0, p.stderr)
        name = p.stdout.splitlines()[0]
        day = self.lines()[0]["ts"][:10]
        self.assertEqual(os.path.basename(name), "runs-%s-%s.jsonl" % (day, SESS[:8]))
        self.assertTrue(os.path.exists(os.path.join(self.cwd, name)))

    def test_verdicts(self):
        self.populate()
        v = json.dumps({"ace17": {"verdict": "pass", "note": "n", "security_warning": True},
                        "fff": {"verdict": "misuse"}})
        out = os.path.join(self.cwd, "o.jsonl")
        p = self.collect("--verdicts", v, "-o", out, "--session", SESS)
        self.assertEqual(p.returncode, 0, p.stderr)
        with open(out) as f:
            rs = {r["agent_id"]: r for r in map(json.loads, f)}
        self.assertEqual((rs["ace17bbb"]["verdict"], rs["ace17bbb"]["note"], rs["ace17bbb"]["security_warning"]),
                         ("pass", "n", True))
        self.assertIn("ace99ccc"[:8], p.stdout.splitlines()[-1])
        # from file
        vf = os.path.join(self.cwd, "v.json")
        with open(vf, "w") as f:
            f.write(json.dumps({"ace99": {"verdict": "fail"}}))
        p = self.collect("--verdicts", "@" + vf, "-o", out)
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_verdict_errors(self):
        self.populate()
        for key in ("ace", "zzz"):
            p = self.collect("--verdicts", json.dumps({key: {"verdict": "pass"}}))
            self.assertEqual(p.returncode, 2)
            self.assertIn(key, p.stderr)
        p = self.collect("--verdicts", json.dumps({"fff": {"verdict": "great"}}))
        self.assertEqual(p.returncode, 2)

    def test_nothing(self):
        os.makedirs(self.tdir)
        p = self.collect()
        self.assertEqual(p.returncode, 1)
        self.assertEqual(len(p.stderr.strip().splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
