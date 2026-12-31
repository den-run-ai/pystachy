"""Unit tests of tools/ircheck_census.py: its parsing, its counts, and a run with a stand-in compiler."""
from __future__ import annotations

import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ircheck_census as census

WARN = ("pystachy: warning: internal check failed in @c.0.1 (block L8: rt operand 0 reads %t26 as str without a proof that it "
        "is not None); the compiled program may misbehave. Please report it at https://github.com/den-run-ai/pystachy/issues.")


class CensusTests(unittest.TestCase):
    def test_a_variant_puts_its_pragma_among_the_leading_comments(self):
        self.assertEqual(census.variant_source(b"x = 1\n", "plain"), b"x = 1\n")
        self.assertEqual(census.variant_source(b"x = 1\n", "dynamic-any"), b"# pystachy: dynamic-any\nx = 1\n")
        # (after a shebang and a coding declaration, which must stay on the first two lines; the
        # source's own bytes, which need not be UTF-8)
        latin = b"#!/usr/bin/env python3\n# -*- coding: latin-1 -*-\ns = '\xe9'\n"
        self.assertEqual(census.variant_source(latin, "python-int"),
                         b"#!/usr/bin/env python3\n# -*- coding: latin-1 -*-\n# pystachy: python-int\ns = '\xe9'\n")
        self.assertEqual(census.variant_source(b"# coding: latin-1\n# a comment\nx = 1\n", "dynamic-any"),
                         b"# coding: latin-1\n# pystachy: dynamic-any\n# a comment\nx = 1\n")

    def test_a_warnings_kind_leaves_out_values_and_slots(self):
        other = WARN.replace("@c.0.1", "@f.g").replace("L8", "L3").replace("%t26", "%k.box.15")
        tag = ("pystachy: warning: internal check failed in @c.3.1 (block L9: dyn.payload of float needs tag "
               "@pys_dyntype_float for %t27); the compiled program may misbehave.")
        kinds = census.warning_kinds("\n".join([WARN, "4", other, tag, "pystachy: warning: something else"]))
        self.assertEqual(kinds, ["rt operand 0 reads % as str without a proof that it is not None"] * 2
                         + ["dyn.payload of float needs tag @pys_dyntype_float for %"])

    def test_an_outcome_is_ok_warn_reject_or_crash(self):
        self.assertEqual(census.outcome(0, ""), ("ok", []))
        self.assertEqual(census.outcome(0, WARN)[0], "warn")
        self.assertEqual(census.outcome(1, "p.py:3: error: name 'x' is not defined"), ("reject", []))
        self.assertEqual(census.outcome(1, "Traceback (most recent call last):"), ("crash", []))
        self.assertEqual(census.outcome(139, ""), ("crash", []))

    def test_a_kind_counts_once_for_each_program(self):
        results = [{"variant": "plain", "state": "warn", "warnings": ["a", "a", "b"]},
                   {"variant": "plain", "state": "ok", "warnings": []},
                   {"variant": "dynamic-any", "state": "warn", "warnings": ["a"]}]
        s = census.summary(results)
        self.assertEqual(dict(s["plain"]["states"]), {"warn": 1, "ok": 1})
        self.assertEqual(dict(s["plain"]["kinds"]), {"a": 1, "b": 1})
        self.assertEqual(dict(s["dynamic-any"]["kinds"]), {"a": 1})

    def test_a_copy_that_fails_leaves_nothing_beside_the_program(self):
        with tempfile.TemporaryDirectory() as tmp:
            program = Path(tmp) / "a.py"
            program.write_text("x = 1\n")
            with patch.object(census, "variant_source", side_effect=OSError("no space")), self.assertRaises(OSError):
                census.compile_variant("/bin/false", program, "dynamic-any", 5)
            self.assertEqual([p.name for p in Path(tmp).iterdir()], ["a.py"])

    def test_a_run_compiles_each_variant_beside_the_program(self):
        # (a stand-in compiler that warns for a program that opts in to dynamic Any and rejects one
        # whose text says so; the variant's copy is gone afterwards)
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "fake-pystachy"
            fake.write_text(f"""#!{sys.executable}
import os, sys
text = open(sys.argv[2]).read()
assert os.environ.get("PYSTACHY_IRCHECK") == "warn"
assert os.path.dirname(os.path.abspath(sys.argv[2])) == {tmp!r}
if "reject" in text:
    print(sys.argv[2] + ":1: error: rejected", file=sys.stderr)
    sys.exit(1)
if "dynamic-any" in text:
    print({WARN!r}, file=sys.stderr)
""")
            fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
            good = Path(tmp) / "good.py"
            good.write_text("print(1)\n")
            bad = Path(tmp) / "bad.py"
            bad.write_text("# reject\n")
            out = Path(tmp) / "out.json"
            env = dict(os.environ, PYSTACHY_IRCHECK="1")
            saved = os.environ.copy()
            os.environ.update(env)
            try:
                self.assertEqual(census.main(["--compiler", str(fake), "--variants", "plain,dynamic-any", "--jobs", "2",
                                              "--json", str(out), str(good), str(bad)]), 0)
            finally:
                os.environ.clear()
                os.environ.update(saved)
            results = {(Path(r["program"]).name, r["variant"]): r for r in json.loads(out.read_text())}
            self.assertEqual(results[("good.py", "plain")]["state"], "ok")
            self.assertEqual(results[("good.py", "dynamic-any")]["state"], "warn")
            self.assertEqual(results[("good.py", "dynamic-any")]["warnings"], ["rt operand 0 reads % as str without a proof that it is not None"])
            self.assertEqual(results[("bad.py", "plain")]["state"], "reject")
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ["bad.py", "fake-pystachy", "good.py", "out.json"])


if __name__ == "__main__":
    unittest.main()
