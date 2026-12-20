import json
import os
import subprocess
import sys
import tempfile
import unittest

GUARD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks", "guard.py")
SUB = {"agent_type": "haiku-coder", "agent_id": "a1"}


class GuardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = tempfile.mkdtemp()

    def run_raw(self, raw):
        env = dict(os.environ, HOME=self.home)
        p = subprocess.run([sys.executable, GUARD], input=raw, capture_output=True,
                           text=True, env=env)
        self.assertEqual(p.stdout, "")
        return p.returncode

    def run_tool(self, tool, inp, sub=False, cwd="/x"):
        d = {"tool_name": tool, "tool_input": inp, "cwd": cwd}
        if sub:
            d.update(SUB)
        return self.run_raw(json.dumps(d))

    def bash(self, cmd, sub=False):
        return self.run_tool("Bash", {"command": cmd}, sub)

    def blocked(self, cmd, sub=False):
        self.assertEqual(self.bash(cmd, sub), 2, cmd)

    def allowed(self, cmd, sub=False):
        self.assertEqual(self.bash(cmd, sub), 0, cmd)

    # R1
    def test_r1_blocks(self):
        for tool, key in (("Edit", "file_path"), ("Write", "file_path"),
                          ("NotebookEdit", "notebook_path")):
            for p in ("/x/.handoff/tasks.json", self.home + "/.claude/settings.json",
                      self.home + "/.claude-config/a", "~/.claude/x"):
                self.assertEqual(self.run_tool(tool, {key: p}, sub=True), 2, (tool, p))
        self.assertEqual(self.run_tool("Edit", {"file_path": ".handoff/a"}, True, "/x"), 2)
        self.assertEqual(self.run_tool("Edit", {"file_path": "../.handoff/a"}, True, "/x/y"), 2)

    def test_r1_allows(self):
        self.assertEqual(self.run_tool("Edit", {"file_path": "/x/.handoff/tasks.json"}), 0)
        self.assertEqual(self.run_tool("Edit", {"file_path": "/x/src/app.py"}, sub=True), 0)
        self.assertEqual(self.run_tool("Write", {"file_path": "src/app.py"}, True), 0)

    # R2
    def test_r2_blocks(self):
        for c in ("echo hi > .handoff/a", "echo hi >> .handoff/a", "echo x | tee .handoff/a",
                  "sed -i s/a/b/ .handoff/a", "rm .handoff/a", "mv .handoff/a b",
                  "cp x .handoff/a", "truncate -s0 .handoff/a", "touch .handoff/a",
                  "python3 -c \"open('.handoff/a','w')\"", "node x.js .handoff",
                  "perl -e 1 .handoff/a"):
            self.blocked(c, sub=True)

    def test_r2_allows(self):
        for c in ("cat .handoff/PROGRESS.md", "head -5 .handoff/a", "grep x .handoff/a",
                  "jq . .handoff/tasks.json", "ls .handoff", "wc -l .handoff/a",
                  "cat .handoff/a 2>/dev/null"):
            self.allowed(c, sub=True)
        self.allowed("echo hi > .handoff/a")  # main session

    # R3
    def test_r3_blocks(self):
        for c in ("git push --force", "git push -f", "git push -fu origin main",
                  "git push origin +main", "git -C dir push -f", "git -c k=v push --force",
                  "/usr/bin/git push -f", "FOO=1 git push -f", "sudo git push -f",
                  "bash -c \"git push -f\"", "sh -c 'git push origin +main'",
                  "ls && git push -f", "ls; git push --force", "ls | git push -f",
                  "bash -c \"echo a && git push -f\"", "git push --force --force-with-lease"):
            self.blocked(c)
            self.blocked(c, sub=True)

    # R4
    def test_r4_blocks(self):
        h = self.home
        for t in ("/", "/*", "~", "~/", "$HOME", "${HOME}", "/root", "/home/user/",
                  h, "$HOME/.claude", "~/.claude-config/", "/home/user/*"):
            for f in ("-rf", "-fr", "-r -f", "-Rf", "--recursive --force", "-f -R"):
                self.blocked("rm %s %s" % (f, t))
        for w in ("/bin/rm -rf /root", "sudo rm -rf ~", "FOO=1 rm -rf $HOME",
                  "bash -c 'rm -rf /'", "sh -c \"rm -rf ~/.claude\"",
                  "ls && rm -rf /", "ls; rm -fr /root", "ls | rm -rf /home/user",
                  "rm -rf build /"):
            self.blocked(w)

    # allow
    def test_allows(self):
        for c in ("git push origin main", "git push --force-with-lease origin main",
                  "git push --force-if-includes origin main", "rm -rf build",
                  "rm -rf /home/user/project/node_modules", "rm -r /root",
                  "rm -f /root", "git commit -m \"docs\"",
                  "cat <<EOF\ngit push --force\nrm -rf /\nEOF",
                  "cat <<'EOF' > f\ngit push -f\nEOF\nls",
                  "echo 'unterminated"):
            self.allowed(c)

    def test_fail_open(self):
        self.assertEqual(self.run_raw(""), 0)
        self.assertEqual(self.run_raw("{not json"), 0)
        self.assertEqual(self.run_raw("[]"), 0)
        self.assertEqual(self.run_raw('{"tool_name":"Bash","tool_input":null}'), 0)


if __name__ == "__main__":
    unittest.main()
