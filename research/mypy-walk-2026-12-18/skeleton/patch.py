"""Apply one labelled edit to the skeleton copy and commit it.  usage: patch.py KIND FILE  (old/new on stdin, separated by a line '=====')"""
import subprocess, sys
kind, path = sys.argv[1], sys.argv[2]
old, new = sys.stdin.read().split("\n=====\n")
new = new.rstrip("\n") if not old.endswith("\n") else new
s = open(path).read()
n = s.count(old)
if n != 1:
    sys.exit(f"expected exactly one occurrence in {path}, found {n}")
line = s[: s.index(old)].count("\n") + 1
open(path, "w").write(s.replace(old, new))
g = ["git", "-c", "user.name=probe", "-c", "user.email=probe@example.invalid"]
subprocess.run(g + ["add", "-A"], check=True)
subprocess.run(g + ["commit", "-q", "-m", f"{kind} :: {path}:{line}"], check=True)
print(f"patched {path}:{line} [{kind}]")
