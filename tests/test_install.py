#!/usr/bin/env python3
"""Checks install.sh: idempotent, complete, cleans up stale files, and everything it installs is well formed."""
import json
import os
import re
import subprocess
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AGENTS = {"Explore", "scout", "test-runner", "haiku-coder", "sonnet-coder", "reviewer"}
SKILLS = {"orchestrate", "handoff", "swarm", "council", "setup-check"}
USER_ONLY = {"swarm", "council"}


def frontmatter(path):
    text = open(path, encoding="utf-8").read()
    m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    assert m, "no frontmatter block in %s" % path
    fields = {}
    for line in m.group(1).splitlines():
        k, sep, v = line.partition(": ")
        assert sep and re.fullmatch(r"[A-Za-z-]+", k), "bad frontmatter line in %s: %r" % (path, line)
        assert ": " not in v or v.startswith(('"', "'")), "unquoted ': ' breaks YAML in %s: %r" % (path, line)
        fields[k] = v
    return fields, m.group(2)


class InstallTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.home = cls.tmp.name
        cls.c = os.path.join(cls.home, ".claude")
        cls.run_install()

    @classmethod
    def run_install(cls):
        subprocess.run(["bash", os.path.join(REPO, "install.sh")], check=True, env=dict(os.environ, HOME=cls.home))

    def snapshot(self):
        out = {}
        for root, _, files in os.walk(self.c):
            for f in files:
                p = os.path.join(root, f)
                out[os.path.relpath(p, self.c)] = open(p, "rb").read()
        return out

    def test_idempotent(self):
        before = self.snapshot()
        self.run_install()
        self.assertEqual(before, self.snapshot())

    def test_agents(self):
        names = {f[:-3] for f in os.listdir(os.path.join(self.c, "agents"))}
        self.assertEqual(names, AGENTS)
        for n in names:
            fm, body = frontmatter(os.path.join(self.c, "agents", n + ".md"))
            self.assertEqual(fm["name"], n)
            for key in ("description", "tools", "model"):
                self.assertIn(key, fm, "%s lacks %s" % (n, key))
            self.assertTrue(body.strip())
            self.assertNotIn("mcp__", fm["tools"])
        self.assertNotIn("Bash", frontmatter(os.path.join(self.c, "agents", "scout.md"))[0]["tools"])
        for ro in ("scout", "Explore", "test-runner", "reviewer"):
            tools = frontmatter(os.path.join(self.c, "agents", ro + ".md"))[0]["tools"]
            self.assertFalse({"Edit", "Write"} & set(re.split(r",\s*", tools)), ro)

    def test_skills(self):
        names = set(os.listdir(os.path.join(self.c, "skills")))
        self.assertEqual(names, SKILLS)
        for n in names:
            fm, body = frontmatter(os.path.join(self.c, "skills", n, "SKILL.md"))
            self.assertEqual(fm["name"], n)
            self.assertIn("description", fm)
            self.assertEqual(fm.get("disable-model-invocation") == "true", n in USER_ONLY, n)
            self.assertLess(len(body.splitlines()), 500)

    def test_settings_and_hooks(self):
        st = json.load(open(os.path.join(self.c, "settings.json")))
        self.assertGreaterEqual(len(st["permissions"]["deny"]), 14)
        events = st["hooks"]
        self.assertEqual(set(events), {"PreToolUse", "PostToolUse", "SubagentStop", "SessionStart"})
        for groups in events.values():
            for g in groups:
                for h in g["hooks"]:
                    m = re.search(r'\$HOME/\.claude/hooks/([\w.]+)', h["command"])
                    self.assertTrue(m, h["command"])
                    p = os.path.join(self.c, "hooks", m.group(1))
                    self.assertTrue(os.path.isfile(p) and os.access(p, os.X_OK), p)

    def test_claude_md_short(self):
        lines = open(os.path.join(self.c, "CLAUDE.md")).read().splitlines()
        self.assertLess(len(lines), 40)

    def test_no_private_pointers_in_repo(self):
        bad = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|@(gmail|googlemail)\.")
        for root, dirs, files in os.walk(REPO):
            dirs[:] = [d for d in dirs if d not in (".git", ".handoff", "__pycache__")]
            for f in files:
                p = os.path.join(root, f)
                self.assertFalse(bad.search(open(p, encoding="utf-8", errors="replace").read()), p)

    def test_stale_files_removed(self):
        stale = os.path.join(self.c, "agents", "old-agent.md")
        open(stale, "w").write("x")
        with open(os.path.join(self.c, ".claude-config-manifest"), "a") as f:
            f.write("agents/old-agent.md\n")
        keep = os.path.join(self.c, "agents", "users-own.md")
        open(keep, "w").write("x")
        self.run_install()
        self.assertFalse(os.path.exists(stale))
        self.assertTrue(os.path.exists(keep))
        os.remove(keep)


if __name__ == "__main__":
    unittest.main()
