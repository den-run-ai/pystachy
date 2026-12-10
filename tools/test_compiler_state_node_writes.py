"""The program a restarted inference attempt reuses is the program as its loader built it.

The driver reuses the loaded program across attempts (driver.compile_program) and undoes what an
attempt wrote into its syntax tree (syntax.undo_writes), or, for a round from mark A, what it wrote
after prepare's normalizing (syntax.undo_writes_to). These tests hold every compiler write into
a tree to syntax's logged writers (check_node_writes), check the writers' undo, and compile programs
that restart, comparing the tree after each undo with the load, or with the tree at the mark.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from check_node_writes import ROOT, read_sources, validate_sources

sys.path.insert(0, str(ROOT))
from src.pystachy_compiler import syntax, utils
from src.pystachy_compiler.syntax import Node, mk

# Compile PROGRAM hosted, fingerprinting the loaded modules after each load, at each mark A (where
# prepare's normalizing ends) and after each undo (argv: ROOT PROGRAM OUT [unlogged]: with "unlogged",
# put_chk writes without logging, a negative control); writes {"loads", "undos": [the tree is the
# load's?], "rounds": [the tree is mark A's?], "status"} to OUT.
HARNESS = r'''
import hashlib, json, os, sys
root, program, out = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, root)
os.chdir(root)
os.environ["PYSTACHY_IRCHECK"] = "0"
os.environ["PYSTACHY_PROGRAM_CACHE"] = "0"
from src.pystachy_compiler import driver, loader, program as stages, syntax, flow
from src.pystachy_compiler.module import Mod
from src.pystachy_compiler.syntax import Node

def fingerprint(top):
    seen = {}
    h = hashlib.sha256()
    stack = [top]
    while stack:
        o = stack.pop()
        if isinstance(o, (Node, Mod)):
            if id(o) in seen:
                h.update(f"@{seen[id(o)]};".encode())
                continue
            seen[id(o)] = len(seen)
            for k, v in sorted(vars(o).items(), reverse=True):
                stack.append(v)
                stack.append(("=", k))
        elif isinstance(o, tuple) and len(o) == 2 and o[0] == "=":
            h.update(f"{o[1]}=".encode())
        elif isinstance(o, dict):
            h.update(f"d{len(o)}".encode())
            for k in reversed(list(o)):
                stack.append(o[k])
                stack.append(("=", repr(k)))
        elif isinstance(o, list):
            h.update(f"l{len(o)}".encode())
            stack.extend(reversed(o))
        else:
            h.update(repr(o).encode() + b";")
    return h.hexdigest()

state = {"loads": 0, "undos": [], "rounds": []}
load = loader.Loader.program
def observed_load(self, path, src):
    mods = load(self, path, src)
    state["loads"] += 1
    state["mods"] = mods
    state["fp"] = fingerprint(mods)
    return mods
loader.Loader.program = observed_load
undo = driver.undo_writes
def undone():
    undo()
    state["undos"].append(fingerprint(state["mods"]) == state["fp"])
driver.undo_writes = undone
marked = stages.gen_normalized
def at_mark(self, own, tvdefs):
    state["mark"] = fingerprint(state["mods"])
    return marked(self, own, tvdefs)
stages.gen_normalized = at_mark
undo_to = driver.undo_writes_to
def undone_to(mark):
    undo_to(mark)
    state["rounds"].append(fingerprint(state["mods"]) == state["mark"])
driver.undo_writes_to = undone_to
if len(sys.argv) > 4:
    def unlogged(n, chk):
        n.chk = chk
    flow.put_chk = unlogged
sys.argv = [os.path.join(root, "pystachy.py"), "ir", program, "-o", os.devnull]
status = "ok"
try:
    driver.main()
except SystemExit as e:
    status = f"exit {e.code}"
json.dump({"loads": state["loads"], "undos": state["undos"], "rounds": state["rounds"], "status": status}, open(out, "w"))
'''


def compile_restarted(program, unlogged=False):
    with tempfile.TemporaryDirectory() as tmp:
        harness = Path(tmp) / "harness.py"
        harness.write_text(HARNESS)
        out = Path(tmp) / "out.json"
        args = [sys.executable, "-I", str(harness), str(ROOT), program, str(out)] + (["unlogged"] if unlogged else [])
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYSTACHY_")}
        if (ROOT / program).with_suffix(".path").exists():
            env["PYSTACHY_PATH"] = (ROOT / program).with_suffix(".path").read_text().strip()  # (as tests/run.sh)
        subprocess.run(args, check=True, env=env, capture_output=True, timeout=600)
        return json.loads(out.read_text())


class NodeWriteTests(unittest.TestCase):
    def test_current_tree_writes_through_the_log(self):
        self.assertEqual(validate_sources(read_sources()), [])

    def test_a_direct_write_is_reported(self):
        made = "from src.pystachy_compiler.syntax import Node, mk\ndef f(n: Node) -> None:\n    c = mk('pass', '', 1, [])\n    c.kids = []\n"
        self.assertEqual([e for e in validate_sources({"added": made}) if "added.py" in e], [])
        for body in ("n.kids = []", "n.kids[0] = n", "n.kids.append(n)", "n.chk = True", "n.kind = 'pass'", "n.s = 'x'", "del n.kids[0]"):
            with self.subTest(body=body):
                errors = validate_sources({"added": f"from src.pystachy_compiler.syntax import Node\ndef f(n: Node) -> None:\n    {body}\n"})
                self.assertTrue(any(e.startswith("added.py:3: added.f writes a node's") for e in errors), errors)
        # (a module that names no Node holds none in a variable: its s and line are other records')
        self.assertEqual([e for e in validate_sources({"added": "def f(i) -> None:\n    i.s = 'x'\n    i.line = 1\n"}) if "added.py" in e], [])

    def test_undo_restores_each_write(self):
        a, b = mk("name", "a", 1, []), mk("name", "b", 2, [])
        n = mk("call", "f", 3, [a])
        before = (n.kind, n.s, list(n.kids), n.kids, a.chk, a.mchk, a.memo)
        syntax.WRITING[0] = True
        try:
            syntax.put_kid(n, -1, b)
            syntax.add_kid(n, a)
            syntax.put_kind(n, "attr")
            syntax.put_s(n, "g")
            syntax.put_chk(a, True)
            syntax.put_mchk(a, "m")
            syntax.put_memo(a, 7)
            kept = n.kids
            syntax.put_kids(n, [])
            self.assertEqual((n.kind, n.s, n.kids, kept, a.chk, a.mchk, a.memo), ("attr", "g", [], [b, a], True, "m", 7))
            syntax.undo_writes()
        finally:
            syntax.WRITING[0] = False
        self.assertEqual((n.kind, n.s, list(n.kids), n.kids, a.chk, a.mchk, a.memo), before)
        self.assertIs(n.kids, before[3])
        self.assertEqual(syntax.WRITES, [])

    def test_a_leaf_grows_a_list_of_its_own(self):
        # leaves share NOKIDS (#1181); add_kid gives one a list of its own, logged and undone,
        # and a node of another kind keeps the list it was made with
        a, b = mk("name", "a", 1, []), mk("str", "b", 1, [])
        kids: list[Node] = []
        c = mk("call", "", 1, kids)
        self.assertIs(a.kids, syntax.NOKIDS)
        self.assertIs(b.kids, syntax.NOKIDS)
        self.assertIs(c.kids, kids)
        self.assertIs(syntax.mk("name", "a", 1, [b]).kids[0], b)
        syntax.WRITING[0] = True
        try:
            syntax.add_kid(a, b)
            self.assertEqual((a.kids, syntax.NOKIDS, b.kids), ([b], [], []))
            syntax.undo_writes()
        finally:
            syntax.WRITING[0] = False
        self.assertIs(a.kids, syntax.NOKIDS)
        syntax.add_kid(a, b)  # (outside an attempt too)
        self.assertEqual((a.kids, syntax.NOKIDS), ([b], []))
        self.assertIs(utils.clone(b).kids, syntax.NOKIDS)

    def test_writes_are_not_logged_outside_an_attempt(self):
        n = Node("pass", "", 1, [])
        syntax.put_s(n, "x")
        self.assertEqual((n.s, syntax.WRITES), ("x", []))

    def test_a_restarted_compilation_reuses_its_load(self):
        # (two programs whose first attempt widens a type, a builtin base's and a dataclass field's:
        # a round from mark A, the tree as normalizing left it; and one whose recursive alias must
        # normalize again, restarted from the start of prepare, the tree as loaded)
        for program, how in (("tests/programs/classes/builtin_dict_basic.py", "rounds"),
                             ("tests/programs/classes/float_field_int.py", "rounds"),
                             ("tests/programs/classes/builtin_subclass_storage_callable_recursive_alias.py", "undos")):
            with self.subTest(program=program):
                result = compile_restarted(program)
                self.assertEqual(result["status"], "ok")
                self.assertEqual(result["loads"], 1)
                self.assertGreater(len(result[how]), 0)
                self.assertTrue(all(result["undos"] + result["rounds"]), result)

    def test_an_unlogged_write_reaches_the_next_attempt(self):
        # (the control: a chk mark flow writes past the log leaves the tree as the attempt left it;
        # this program's aborted attempt marks one, while float_field_int's writes equal kids lists)
        result = compile_restarted("tests/programs/classes/builtin_dict_basic.py", unlogged=True)
        self.assertEqual(result["loads"], 1)
        self.assertFalse(all(result["rounds"]), result)


if __name__ == "__main__":
    unittest.main()
