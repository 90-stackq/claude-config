#!/usr/bin/env python3
"""Claude Code PreToolUse guard (stdlib only). Exit 0 = allow, exit 2 = block.

Rules:
  R1 (subagents only) Edit/Write/NotebookEdit inside any `.handoff` directory,
     $HOME/.claude or $HOME/.claude-config is blocked; the orchestrator does that.
  R2 (subagents only) Bash that mentions `.handoff` with a write-ish operation
     (>, >>, tee, sed -i, rm, mv, cp, truncate, touch, python/node/perl) is
     blocked. Heuristic: reads (cat, grep, jq, ls...) stay allowed.
  R3 (everyone) git force-push: --force, -f, combined flags with f, +refspec.
     --force-with-lease / --force-if-includes are allowed. Sees through global
     git options, paths, env prefixes, sudo, `bash -c "..."`, && ; | chains.
  R4 (everyone) `rm` with recursive+force flags on /, $HOME, /root, /home/user,
     $HOME/.claude or $HOME/.claude-config (same wrappers as R3).
Heredoc bodies are ignored for R3/R4. Any unexpected error fails open (exit 0).
"""
import fnmatch
import json
import os
import re
import shlex
import sys

WRAPPERS = {"sudo", "env", "command", "nohup", "time", "exec", "nice", "xargs"}
SHELLS = {"bash", "sh", "zsh", "dash"}
GIT_OPTS_WITH_ARG = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}
WRITEISH = re.compile(
    r"(>|\btee\b|\bsed\b[^|;&]*\s-\w*i|\b(rm|mv|cp|truncate|touch|python3?|node|perl)\b)")
HEREDOC = re.compile(r"(<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n).*?\n[ \t]*\2[ \t]*(?:\n|$)", re.S)


def strip_heredocs(cmd):
    return HEREDOC.sub(lambda m: m.group(1), cmd)


def home():
    return os.path.normpath(os.environ.get("HOME") or os.path.expanduser("~"))


def check_path(path, cwd):
    """R1: return True if path is protected."""
    p = os.path.expanduser(path)
    p = os.path.normpath(os.path.join(cwd or "", p))
    for q in {p, os.path.realpath(p)}:
        if ".handoff" in q.split(os.sep):
            return True
        for d in (".claude", ".claude-config"):
            base = os.path.join(home(), d)
            if q == base or q.startswith(base + os.sep):
                return True
    return False


def norm_target(t, cwd=""):
    h = home()
    t = t.replace("${HOME}", h).replace("$HOME", h)
    if t == "~" or t.startswith("~/"):
        t = h + t[1:]
    if t.endswith("/*"):
        t = t[:-2]
    if t and not t.startswith("/") and cwd:
        t = os.path.join(cwd, t)  # relative target: resolve against the hook's cwd
    t = os.path.normpath(t) if t else t
    return t.rstrip("/") or "/"


def git_force(args):
    """args = tokens after 'git'. True if it is a force push."""
    i = 0
    while i < len(args) and args[i].startswith("-"):
        i += 2 if args[i] in GIT_OPTS_WITH_ARG else 1
    if i >= len(args) or args[i] != "push":
        return False
    for a in args[i + 1:]:
        if a == "--force" or (a.startswith("-") and not a.startswith("--") and "f" in a):
            return True
        if len(a) > 1 and a.startswith("+"):
            return True
    return False


def rm_danger(args, cwd=""):
    rec = force = False
    targets = []
    opts = True
    for a in args:
        if opts and a == "--":
            opts = False
        elif opts and a.startswith("--"):
            rec |= a == "--recursive"
            force |= a == "--force"
        elif opts and a.startswith("-") and len(a) > 1:
            rec |= "r" in a or "R" in a
            force |= "f" in a
        else:
            targets.append(a)
    if not (rec and force):
        return False
    h = home()
    bad = {"/", h, "/root", "/home/user", h + "/.claude", h + "/.claude-config"}
    for t in targets:
        n = norm_target(t, cwd)
        if n in bad or (any(c in n for c in "*?[") and any(fnmatch.fnmatch(b, n) for b in bad)):
            return True
    return False


def check_tokens(toks, depth=0, cwd=""):
    """Check one command segment. Return a block message or None."""
    i = 0
    while i < len(toks) and (re.match(r"^\w+=", toks[i]) or os.path.basename(toks[i]) in WRAPPERS):
        i += 1
        while i < len(toks) and toks[i].startswith("-") and os.path.basename(toks[i - 1]) in WRAPPERS:
            i += 1
    if i >= len(toks):
        return None
    cmd, args = os.path.basename(toks[i]), toks[i + 1:]
    if cmd in SHELLS and depth < 5:
        for j, a in enumerate(args):
            if re.match(r"^-\w*c$", a) and j + 1 < len(args):
                return check_command(args[j + 1], depth + 1, cwd)
    if cmd == "git" and git_force(args):
        return "git force-push is blocked; use --force-with-lease or ask the user."
    if cmd == "rm" and rm_danger(args, cwd):
        return "rm -rf on a protected directory is blocked; delete a specific subpath instead."
    return None


def check_command(cmd, depth=0, cwd=""):
    cmd = strip_heredocs(cmd).replace("\n", " ; ")
    try:
        lex = shlex.shlex(cmd, posix=True, punctuation_chars=True)
        lex.whitespace_split = True
        toks = list(lex)
    except ValueError:
        return regex_fallback(cmd)
    seg = []
    for t in toks + [";"]:
        if t and set(t) <= set("&|;()"):
            msg = check_tokens(seg, depth, cwd) if seg else None
            if msg:
                return msg
            seg = []
        else:
            seg.append(t)
    return None


def regex_fallback(cmd):
    if re.search(r"\bgit\b.*\bpush\b.*(\s--force(\s|$)|\s-\w*f\w*(\s|$)|\s\+\S)", cmd):
        return "git force-push is blocked; use --force-with-lease or ask the user."
    if re.search(r"\brm\b(?=.*\s-\w*[rR])(?=.*\s-\w*f)[^;&|]*\s(/|~|\$HOME|\$\{HOME\}|/root|/home/user)/?\*?(\s|$)", cmd):
        return "rm -rf on a protected directory is blocked; delete a specific subpath instead."
    return None


def evaluate(data):
    tool = data.get("tool_name")
    inp = data.get("tool_input") or {}
    sub = "agent_id" in data or "agent_type" in data
    if tool in ("Edit", "Write", "NotebookEdit"):
        path = inp.get("file_path") or inp.get("notebook_path")
        if sub and path and check_path(path, data.get("cwd") or ""):
            return "Blocked: only the orchestrator edits .handoff or ~/.claude files; report instead."
    elif tool == "Bash":
        cmd = inp.get("command") or ""
        if sub and ".handoff" in cmd:
            c = re.sub(r"\d*>&\d|\d*>>?\s*/dev/null", "", cmd)
            if WRITEISH.search(c):
                return "Blocked: only the orchestrator writes to .handoff; report instead (reads are fine)."
        return check_command(cmd, 0, data.get("cwd") or "")
    return None


def main():
    try:
        msg = evaluate(json.loads(sys.stdin.read()))
    except Exception:
        return 0
    if msg:
        sys.stderr.write(msg + "\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
