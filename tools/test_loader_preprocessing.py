"""Loader preprocessing and import resolution match their independent controls."""
from importlib.machinery import PathFinder
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.pystachy_compiler import analysis, loader
from src.pystachy_compiler.lexer import Lexer
from src.pystachy_compiler.module import Mod
from src.pystachy_compiler.parser import Parser
from src.pystachy_compiler.syntax import mk, names_in


def parsed(source):
    return Parser(Lexer(source, 1).file()).module()


class ImportFileKindTests(unittest.TestCase):
    @staticmethod
    def candidate(path, kind, target):
        path.parent.mkdir(parents=True, exist_ok=True)
        if kind == "directory":
            path.mkdir()
        elif kind == "fifo":
            os.mkfifo(path)
        else:
            path.symlink_to(target)

    def test_source_candidates_follow_cpython_regular_file_rule(self):
        kinds = ["directory", "symlink"] + (["fifo"] if hasattr(os, "mkfifo") else [])
        for suffix in ("chosen.py", "chosen/__init__.py"):
            for kind in kinds:
                with self.subTest(candidate=suffix, kind=kind), tempfile.TemporaryDirectory() as temporary:
                    root = Path(temporary)
                    first, last = root / "first", root / "last"
                    first.mkdir()
                    last.mkdir()
                    target = root / "target.py"
                    target.write_text("VALUE = 31\n")
                    (last / "chosen.py").write_text("VALUE = 32\n")
                    self.candidate(first / suffix, kind, target)
                    directories = [str(first), str(last)]
                    expected = PathFinder.find_spec("chosen", directories)
                    self.assertIsNotNone(expected)
                    self.assertEqual(loader.Loader(directories).filepath("chosen"), expected.origin)

    def test_ffi_nonregular_candidates_do_not_hide_the_builtin(self):
        root = Path(__file__).resolve().parent.parent
        kinds = ["directory"] + (["fifo"] if hasattr(os, "mkfifo") else [])
        for suffix in ("ffi.py", "ffi/__init__.py"):
            for kind in kinds:
                with self.subTest(candidate=suffix, kind=kind), tempfile.TemporaryDirectory() as temporary:
                    work = Path(temporary)
                    source = work / "main.py"
                    source.write_text('import ffi\nprint("ok")\n')
                    self.candidate(work / suffix, kind, work / "unused.py")
                    environment = {key: value for key, value in os.environ.items()
                                   if not key.startswith("PYSTACHY_")}
                    environment["PYSTACHY_HOME"] = str(root)
                    result = subprocess.run([sys.executable, str(root / "pystachy.py"), "ir", str(source)],
                                            env=environment, capture_output=True, timeout=10)
                    self.assertEqual(result.returncode, 0, result.stderr.decode())
                    self.assertIn(b"define i32 @main(", result.stdout)

    def test_program_tempfile_replaces_the_builtin(self):
        # A program's own tempfile.py comes first, as under CPython (driver.prefer_program_modules):
        # its functions, never lib/_pystachy_tempfile.py's (loader.tempfile_calls), nor the builtin
        # mkdtemp(); without one, the calls are lib's. Not a corpus case: tests/ shadows no stdlib name
        root = Path(__file__).resolve().parent.parent
        mains = {"import": 'import tempfile\nprint(tempfile.gettempdir())\n'
                           'print(tempfile.NamedTemporaryFile("w"))\nprint(tempfile.mkdtemp())\n',
                 "from": 'from tempfile import NamedTemporaryFile, gettempdir, mkdtemp\n'
                         'print(gettempdir(), NamedTemporaryFile("w"), mkdtemp())\n'}
        own = ('def gettempdir():\n    return "own gettempdir"\n'
               'def NamedTemporaryFile(mode):\n    return "own named " + mode\n'
               'def mkdtemp():\n    return "own mkdtemp"\n')
        environment = {key: value for key, value in os.environ.items() if not key.startswith("PYSTACHY_")}
        environment["PYSTACHY_HOME"] = str(root)
        for form, main in mains.items():
            for suffix in ("tempfile.py", "tempfile/__init__.py", ""):
                with self.subTest(form=form, own=suffix), tempfile.TemporaryDirectory() as temporary:
                    work = Path(temporary)
                    source = work / "main.py"
                    source.write_text(main)
                    if suffix:
                        (work / suffix).parent.mkdir(parents=True, exist_ok=True)
                        (work / suffix).write_text(own)
                    result = subprocess.run([sys.executable, str(root / "pystachy.py"), "ir", str(source)],
                                            env=environment, capture_output=True, timeout=60, cwd=root)
                    self.assertEqual(result.returncode, 0, result.stderr.decode())
                    for text in (b"own gettempdir", b"own named ", b"own mkdtemp"):
                        self.assertEqual(text in result.stdout, bool(suffix), text)
                    self.assertEqual(b"_pystachy_tempfile" in result.stdout, not suffix)

    def test_strptime_import(self):
        # A module that imports datetime and reads an attribute named strptime imports _strptime,
        # after its docstring and __future__ imports, under the compiler's name (loader.strptime_import)
        def first(source):
            body = parsed(source)
            loader.strptime_import(body)
            return [(st.kind, st.s, [a.s for a in st.kids]) for st in body.kids]

        injected = ("import", "", ["_pys_strptime"])
        self.assertEqual(first('import datetime\ndatetime.datetime.strptime("1", "%d")\n')[0], injected)
        self.assertEqual(first('from datetime import datetime as d\ndef f():\n    return d.strptime("1", "%d")\n')[0], injected)
        self.assertEqual(first('def f():\n    import datetime\n    return datetime.datetime.strptime\n')[0], injected)
        self.assertEqual(first('"""Doc."""\nfrom __future__ import annotations\nimport datetime\nx = datetime.datetime.strptime\n')[2], injected)
        for source in ('import datetime\nprint(datetime.datetime.now)\n',
                       'class T:\n    def strptime(self):\n        return 1\nprint(T().strptime())\n',
                       'import time\nprint(time.strptime)\n'):
            with self.subTest(source=source):
                self.assertNotIn(injected, first(source))

    def test_program_datetime_or_strptime_keeps_its_own(self):
        # The import is lib's _strptime only where datetime and _strptime are lib's: a program's own
        # datetime.py (whose strptime may be anything) gets none, nor does its own _strptime.py,
        # whose import in datetime.strptime() stays rejected; its own time.py changes nothing, as
        # CPython's time is a builtin module, as Pystachy's is. A helper module's strptime imports it
        root = Path(__file__).resolve().parent.parent
        main = 'import datetime\nprint(datetime.datetime.strptime("2024", "%Y"))\n'
        own_datetime = 'class datetime:\n    @staticmethod\n    def strptime(s: str, f: str) -> str:\n        return "mine-datetime " + s\n'
        environment = {key: value for key, value in os.environ.items() if not key.startswith("PYSTACHY_")}
        environment["PYSTACHY_HOME"] = str(root)
        for own, text in (("", ""), ("datetime.py", own_datetime), ("_strptime.py", 'print("own")\n'),
                          ("time.py", 'print("mine-time")\n'), ("helper", "")):
            with self.subTest(own=own), tempfile.TemporaryDirectory() as temporary:
                work = Path(temporary)
                source = work / "main.py"
                if own == "helper":
                    (work / "helper.py").write_text(main.replace("print(", "def parsed():\n    return ("))
                    source.write_text("import datetime\nimport helper\nprint(helper.parsed())\n")
                else:
                    source.write_text(main)
                    if own:
                        (work / own).write_text(text)
                result = subprocess.run([sys.executable, str(root / "pystachy.py"), "ir", str(source)],
                                        env=environment, capture_output=True, timeout=120, cwd=root)
                if own == "_strptime.py":
                    self.assertEqual(result.returncode, 1)
                    self.assertIn(b"importing module '_strptime' in a function", result.stderr)
                    continue
                self.assertEqual(result.returncode, 0, result.stderr.decode())
                self.assertEqual(b"@f._strptime$_strptime" in result.stdout, own != "datetime.py")
                self.assertEqual(b"mine-datetime" in result.stdout, own == "datetime.py")
                self.assertNotIn(b"mine-time", result.stdout)


    def test_os_stat_calls(self):
        # Calls of os.stat() and os.lstat() through a name that only top-level imports bind become
        # calls of lib/_pystachy_osstat.py's (loader.os_stat_calls); a rebound or local name, a
        # function as a value and dir_fd= keep os's, as before
        def callees(source):
            body = parsed(source)
            loader.os_stat_calls(body)
            found = []

            def walk(n):
                if n.kind == "call" and n.kids and n.kids[0].kind == "name":
                    found.append(n.kids[0].s)
                for k in n.kids:
                    walk(k)
            walk(body)
            imports = [(st.s, [a.s for a in st.kids]) for st in body.kids if st.kind == "import"]
            return found, imports

        for source, want in [('import os\nos.stat("a")\nos.lstat("b")\n', ["_pys_os_stat", "_pys_os_lstat"]),
                             ('import os\nimport os.path\nprint(os.stat("a", follow_symlinks=False))\n', ["print", "_pys_os_stat"]),
                             ('import os as o\no.stat(path="a")\n', ["_pys_os_stat"]),
                             ('from os import stat as s\ns("a")\n', ["_pys_os_stat"])]:
            with self.subTest(source=source):
                found, imports = callees(source)
                self.assertEqual([f for f in found if f != "print" or "print" in want], want)
                self.assertIn(("from", ["_pys_os_stat", "_pys_os_lstat"] if "_pys_os_lstat" in want else ["_pys_os_stat"]), imports)
        for source in ['import os\nos = 3\nos.stat("a")\n', 'import os\ndef f():\n    os = 1\nos.stat("a")\n',
                       'import os\nf = os.stat\n', 'import os\nos.stat("a", dir_fd=3)\n',
                       'from os import stat\ng = stat\nstat("a")\n', 'import os\nos.stat(*["a"])\n']:
            with self.subTest(source=source):
                found, imports = callees(source)
                self.assertNotIn("_pys_os_stat", found)
                self.assertNotIn("_pystachy_osstat", str(imports))


    def test_os_stat_result_names(self):
        # os.stat_result read as a class (in a def's or an annotated assignment's annotations, and as
        # isinstance()'s and issubclass()'s second argument) becomes lib/_pystachy_osstat.py's
        # class's name (loader.os_stat_calls); called, subclassed, read through, quoted or read
        # elsewhere through a from import, it stays os's, which the compiler rejects as before
        def names(source):
            body = parsed(source)
            loader.os_stat_calls(body)
            found = []

            def walk(n):
                if n.kind == "name" and n.s.startswith("_pys_os_"):
                    found.append(n.s)
                for k in n.kids:
                    walk(k)
            walk(body)
            imports = [(st.s, [a.s for a in st.kids]) for st in body.kids if st.kind == "import"]
            return found, imports

        for source, count in [('import os\ndef f(r: os.stat_result) -> os.stat_result:\n    return r\n', 2),
                              ('import os as o\nx: dict[str, o.stat_result] = {}\ny: o.stat_result | None = None\n', 2),
                              ('from os import stat_result\ndef f(r: stat_result) -> bool:\n    return isinstance(r, (int, stat_result))\n', 2),
                              ('import os\nprint(issubclass(type(os.stat(".")), os.stat_result))\n', 1)]:
            with self.subTest(source=source):
                found, imports = names(source)
                self.assertEqual(found.count("_pys_os_stat_result"), count)
                self.assertIn("_pys_os_stat_result", str(imports))
                self.assertNotIn("stat_result", [a for st, aliases in imports if st == "from" for a in aliases if a != "_pys_os_stat_result"])
        for source in ['import os\nos.stat_result((1,) * 10)\n', 'import os\nclass S(os.stat_result):\n    pass\n',
                       'import os\nprint(os.stat_result.n_fields)\n', 'from os import stat_result\ndef f(r: stat_result) -> None:\n    print(stat_result)\n',
                       'import os\ndef f(r: "os.stat_result") -> None:\n    pass\n', 'import os\nT = os.stat_result\n']:
            with self.subTest(source=source):
                found, imports = names(source)
                self.assertNotIn("_pys_os_stat_result", found)
                self.assertNotIn("_pystachy_osstat", str(imports))

    def test_tempdir_calls(self):
        # Calls of tempfile.TemporaryDirectory() through a name that only top-level imports bind
        # become calls of lib/_pystachy_tempdir.py's class, whose module only they import
        # (loader.tempfile_calls); the class as a value, a subclass of it and a star argument stay
        # tempfile's, which the compiler rejects as before
        def made(source):
            body = parsed(source)
            loader.tempfile_calls(body)
            found = []

            def walk(n):
                if n.kind == "call" and n.kids and n.kids[0].kind == "name":
                    found.append(n.kids[0].s)
                for k in n.kids:
                    walk(k)
            walk(body)
            imports = [a.kids[0].s for st in body.kids if st.kind == "import" for a in st.kids if a.kind == "alias" and a.kids]
            return found, imports

        for source, both in [('import tempfile\nwith tempfile.TemporaryDirectory() as d:\n    print(d)\n', False),
                             ('from tempfile import TemporaryDirectory as TD\nt = TD(dir="x", delete=False)\n', False),
                             ('import tempfile as t\nt.TemporaryDirectory(suffix="s")\nt.mkdtemp("s")\n', True)]:
            with self.subTest(source=source):
                found, imports = made(source)
                self.assertIn("_pys_tempfile_TemporaryDirectory", found)
                self.assertIn("_pystachy_tempdir.TemporaryDirectory", imports)
                self.assertEqual(any(m.startswith("_pystachy_tempfile.") for m in imports), both)
                self.assertNotIn("tempfile.TemporaryDirectory", imports)
        for source in ['import tempfile\nC = tempfile.TemporaryDirectory\n', 'import tempfile\ntempfile.TemporaryDirectory(*[])\n',
                       'from tempfile import TemporaryDirectory\nclass S(TemporaryDirectory):\n    pass\nS()\n']:
            with self.subTest(source=source):
                found, imports = made(source)
                self.assertNotIn("_pys_tempfile_TemporaryDirectory", found)
                self.assertNotIn("_pystachy_tempdir.TemporaryDirectory", imports)

    def test_os_stat_calls_leave_lib_modules(self):
        # lib's CPython genericpath and posixpath call os.stat() and os.lstat() in functions that a
        # program using them does not compile: the hook leaves lib's modules alone, so such a
        # program loads no lib/_pystachy_osstat.py, where a call of the program's own does
        root = Path(__file__).resolve().parent.parent
        environment = {key: value for key, value in os.environ.items() if not key.startswith("PYSTACHY_")}
        environment["PYSTACHY_HOME"] = str(root)
        for main, wanted in (('import posixpath\nprint(posixpath.join("a", "b"))\n', False),
                             ('import os\nimport posixpath\nprint(posixpath.join("a", "b"), os.stat(".").st_size >= 0)\n', True)):
            with self.subTest(main=main), tempfile.TemporaryDirectory() as temporary:
                source = Path(temporary) / "main.py"
                source.write_text(main)
                result = subprocess.run([sys.executable, str(root / "pystachy.py"), "ir", str(source)],
                                        env=environment, capture_output=True, timeout=300, cwd=root)
                self.assertEqual(result.returncode, 0, result.stderr.decode())
                self.assertEqual(b"_pystachy_osstat" in result.stdout, wanted)


class BindingTargetTests(unittest.TestCase):
    @staticmethod
    def reference(st, out, walrus):
        # The original list collector remains an independent oracle for dict insertion order.
        kind = st.kind
        if kind in ("assign", "annassign", "augassign", "for", "compfor", "with"):
            names = []
            if kind == "with":
                for item in st.kids[:-1]:
                    if len(item.kids) == 2:
                        names_in(item.kids[1], names)
            for i in range(len(st.kids) - 1 if kind == "assign" else 0 if kind == "with" else 1):
                names_in(st.kids[i], names)
            for name in names:
                out[name] = True
        if walrus:
            analysis.stmt_walrus(st, out)

    @staticmethod
    def statements():
        source = ('a = b = value\n'
                  'a: int\n'
                  'a += (update := 1)\n'
                  'a, (b, *rest), a = (rhs := value)\n'
                  'for a, b in (items := value):\n    hidden = 1\n'
                  'with first() as (a, b), (context := second()) as a:\n    hidden = 1\n'
                  'if (condition := True):\n    hidden = 1\n'
                  'fn = lambda arg=(default := 1): (inside := 2)\n')
        statements = parsed(source).kids
        statements.append(mk("compfor", "", 1,
                             [mk("tuple", "", 1, [mk("name", "a", 1, []), mk("name", "b", 1, [])]),
                              mk("walrus", "items", 1, [mk("name", "value", 1, [])])]))
        return statements

    def test_target_dict_matches_list_collector_and_keeps_duplicates_in_order(self):
        class Writes(dict):
            def __init__(self):
                super().__init__({"first": False, "a": False})
                self.writes = []

            def __setitem__(self, key, value):
                self.writes.append((key, value))
                super().__setitem__(key, value)

        name = mk("name", "a", 1, [mk("name", "ignored_child", 1, [])])
        nested = mk("tuple", "", 1, [name, mk("list", "", 1,
                    [mk("name", "b", 1, []), mk("starred", "", 1, [name])])])
        targets = [name, nested]
        targets.extend(mk(kind, "ignored", 1, [nested])
                       for kind in ("attr", "index", "call", "walrus", "block", "unknown"))
        for target in targets:
            with self.subTest(kind=target.kind):
                names = []
                names_in(target, names)
                expected = Writes()
                for item in names:
                    expected[item] = True
                actual = Writes()
                analysis.target_names(target, actual)
                self.assertEqual(list(actual.items()), list(expected.items()))
                self.assertEqual(actual.writes, expected.writes)

    def test_statement_targets_match_original_collector_with_and_without_walrus(self):
        for statement in self.statements():
            for walrus in (False, True):
                with self.subTest(kind=statement.kind, walrus=walrus):
                    expected = {"first": False, "a": False}
                    actual = dict(expected)
                    self.reference(statement, expected, walrus)
                    analysis.targets(statement, actual, walrus)
                    self.assertEqual(list(actual.items()), list(expected.items()))
                    self.assertNotIn("hidden", actual)
                    self.assertNotIn("inside", actual)

    def test_dict_collectors_do_not_use_the_temporary_names_list_helper(self):
        statements = self.statements()
        with patch.object(analysis, "names_in", side_effect=AssertionError("temporary names list")):
            for statement in statements:
                analysis.targets(statement, {})
            out = {}
            analysis.target_names(mk("tuple", "", 1, [mk("name", "bound", 1, [])]), out)
            self.assertEqual(out, {"bound": True})


class VersionExpressionTests(unittest.TestCase):
    def setUp(self):
        self.instance = loader.Loader([])
        self.module = Mod("", "version.py", "")
        self.module.spec = {"sys": "sys", "alias": "sys"}
        self.module.specat = {"sys": 0, "alias": 0}
        self.instance.pos = 1
        values = loader.VERSIONINFO
        self.version = ["(", values["sys.version_info.major"], values["sys.version_info.minor"],
                        values["sys.version_info.micro"], values["sys.version_info.releaselevel"][:-1],
                        values["sys.version_info.serial"]]

    def value(self, expression, own=False, scope=None):
        node = parsed("result = " + expression + "\n").kids[0].kids[-1]
        return self.instance.version(self.module, node, {} if scope is None else scope, own)

    def test_version_expressions_keep_fields_indices_slices_and_fresh_lists(self):
        cases = {
            "sys.version_info": self.version,
            "alias.version_info": self.version,
            "sys.version_info.major": [self.version[1]],
            "sys.version_info.releaselevel": [self.version[4]],
            "sys.version_info.unknown": [],
            "sys.version_info[0]": [self.version[1]],
            "sys.version_info[-1]": [self.version[5]],
            "sys.version_info[-5]": [self.version[1]],
            "sys.version_info[5]": [],
            "sys.version_info[:2]": self.version[:3],
            "sys.version_info[2:]": ["(", *self.version[3:]],
            "sys.version_info[1:4]": ["(", *self.version[2:5]],
            "sys.version_info[::2]": [],
            "sys.version_info[index]": [],
        }
        for expression, expected in cases.items():
            for own in (False, True):
                with self.subTest(expression=expression, own=own):
                    self.assertEqual(self.value(expression, own), expected)
        first = self.value("sys.version_info")
        first.append("changed")
        self.assertEqual(self.value("sys.version_info"), self.version)

    def test_non_version_expressions_do_not_materialize_version_values(self):
        class Unvisited(dict):
            def values(self):
                raise AssertionError("unrelated expression should not materialize VERSIONINFO")

        with patch.object(loader, "VERSIONINFO", Unvisited(loader.VERSIONINFO)):
            for expression, expected in (("ordinary", []), ("object.field", []), ("object[0]", []),
                                         ("1", ["1"]), ("-2", ["-2"]), ('"final"', ["'final"]),
                                         ('(3, "final")', ["(", "3", "'final"])):
                with self.subTest(expression=expression):
                    self.assertEqual(self.value(expression), expected)
                    self.assertEqual(self.value(expression, own=True), [])
            self.assertEqual(self.value("sys.version_info", scope={"sys": True}), [])
            self.module.rebound["sys"] = True
            self.assertEqual(self.value("sys.version_info.major"), [])

    def test_import_position_and_function_shadowing_still_control_version_recognition(self):
        self.instance.pos = 0
        self.assertEqual(self.value("sys.version_info"), [])
        self.instance.pos = -1
        self.assertEqual(self.value("sys.version_info"), self.version)
        self.instance.fs.spec["sys"] = "sys"
        self.assertEqual(self.value("sys.version_info"), [])
        self.instance.fsure["sys"] = True
        self.assertEqual(self.value("sys.version_info", scope={"sys": True}), self.version)
        self.instance.fs.rebound["sys"] = True
        self.assertEqual(self.value("sys.version_info", scope={"sys": True}), [])


class BinaryOpenScopeTests(unittest.TestCase):
    def test_binding_and_value_uses_disable_builtin_rewriting(self):
        cases = (
            'open = other\n',
            'def open():\n    pass\n',
            'def f(open):\n    pass\n',
            'from somewhere import thing as open\n',
            'f = open\n',
            'open("x", mode=open)\n',
            'class C:\n    def open(self):\n        pass\n    x = open("x", "rb")\n',
            'class C:\n    def open(self):\n        pass\n    def f(self, open):\n        pass\n',
        )
        for source in cases:
            with self.subTest(source=source):
                self.assertTrue(loader.opens_bound(parsed(source)))

    def test_unshadowed_calls_literals_attributes_and_method_bodies(self):
        cases = (
            'open("x", "rb")\n',
            'def f():\n    return open("x", "rb")\n',
            'print("open", b"open", obj.open)\n',
            'def f():\n    return other(open="value")\n',
            'class C:\n    def open(self):\n        return open("x", "rb")\n',
            'class C:\n    def open(self):\n        pass\n    def f(self):\n        return open("x", "rb")\n',
        )
        for source in cases:
            with self.subTest(source=source):
                self.assertFalse(loader.opens_bound(parsed(source)))

    def test_binding_predicates_stop_at_the_first_match(self):
        # A large irrelevant sibling must not be visited after the answer is known.
        tail = mk("block", "", 1, [mk("name", "ordinary", 1, []) for _ in range(500)])
        tree = mk("block", "", 1, [mk("name", "open", 1, []), tail])
        for name in ("opens_bound", "names_open"):
            with self.subTest(predicate=name):
                original = getattr(loader, name)
                with patch.object(loader, name, wraps=original) as visit:
                    self.assertTrue(visit(tree))
                    self.assertLessEqual(visit.call_count, 2)

    def test_binary_calls_are_rewritten_only_when_builtin_is_unshadowed(self):
        for shadowed in (False, True):
            source = ('open = other\n' if shadowed else '') + 'f = open("x", "rb")\n'
            tree = parsed(source)
            loader.binary_opens(tree)
            call = tree.kids[-1].kids[1]
            self.assertEqual(call.kids[0].s, "open" if shadowed else "_pys_bfile_reader")
            self.assertEqual(tree.kids[0].kind, "assign" if shadowed else "import")


class ContextmanagerScopeTests(unittest.TestCase):
    def test_no_contextmanager_import_leaves_class_bodies_unvisited(self):
        tree = parsed('class Base:\n    pass\nclass Child(Base):\n    def f(self):\n        pass\n')
        names = loader.cm_names(tree)
        self.assertEqual(names, [])

        class Unvisited(list):
            def __iter__(self):
                raise AssertionError("unrelated class bodies should not be scanned")

        tree.kids = Unvisited(tree.kids)
        loader.cm_methods(tree, names)

    def test_imported_alias_still_rewrites_contextmanager_methods(self):
        tree = parsed('from contextlib import contextmanager as cm\n'
                      'class C:\n    @cm\n    def opened(self):\n        yield 1\n')
        loader.cm_methods(tree, loader.cm_names(tree))
        cls = next(n for n in tree.kids if n.kind == "class")
        self.assertEqual([n.s for n in cls.kids[0].kids], ["_pys_cm_opened", "opened"])


if __name__ == "__main__":
    unittest.main()
