"""A runtime call's types are an instance of its RUNTIME signature (docs/typed-ir.md#runtime-calls)."""
from contextlib import redirect_stderr
from copy import deepcopy
from io import StringIO
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.pystachy_compiler.gen import Gen
from src.pystachy_compiler.ir import Val, tmpname
from src.pystachy_compiler.loader import Loader
from src.pystachy_compiler.utils import RT_VARS, rt_generic, rt_instance_error, rtsig


SOURCE = """
class T:
    def __init__(self, n: int) -> None:
        self.n = n


def look(d: dict[str, int], k: str) -> int:
    return d[k]


def names() -> list[str]:
    xs = ["a", "b"]
    xs.append("c")
    return xs


def same(a: list[int], b: list[str]) -> bool:
    return a == b


def boxed(take: bool) -> int | str:
    value: int | str = 1 if take else "one"
    return value


def keyed(words: list[str]) -> list[str]:
    return sorted(words, key=len)


def objects() -> int:
    ts = [T(1)]
    return ts[0].n


class Base:
    def __init__(self, n: int) -> None:
        self.n = n

    def __hash__(self) -> int:
        return self.n

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Base) and other.n == self.n


class Derived(Base):
    pass


class R(Exception):
    pass


def joined(xs: list[Derived], ys: list[Base], a: set[Derived], b: set[Base]) -> int:
    return len(xs + ys) + len(a | b) + len(a & b) + len(a ^ b) + len(a - b)


def maybe(d: dict[str, str], k: str) -> int:
    x = d.get(k)
    return -1 if x is None else len(x)


def caught() -> int:
    try:
        raise R("r")
    except R as e:
        return len(str(e))


print(look({"a": 1}, "a"), names(), same([1], ["1"]), boxed(True), keyed(["bb", "a"]), objects(),
      joined([Derived(1)], [Base(2)], {Derived(1)}, {Base(2)}), maybe({"a": "xy"}, "b"), caught())
"""


def compile_functions(source=SOURCE):
    functions = {}
    module = Gen.ir_module

    def capture(gen):
        # (each function as lowering takes it, with the frontend that verifies it)
        for fn in gen.fns:
            functions[fn.f.name] = (gen, deepcopy(fn))
        return module(gen)

    with patch.dict(os.environ, {"PYSTACHY_IRCHECK": "1"}), patch.object(Gen, "ir_module", capture):
        Gen().program(Loader([]).program("runtime_calls.py", source))
    return functions


def calls(fn, name):
    return [i for b in fn.blocks for i in b.code if i.op == "rt" and i.s == name]


class RuntimeCallTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.functions = compile_functions()

    def fn(self, name):
        return self.functions[name][1]

    def test_operands_and_results_have_the_types_of_what_the_call_reads(self):
        [lookup] = calls(self.fn("look"), "dict.getitem")
        self.assertEqual([a.t for a in lookup.a], ["dict[str,int]", "*str"])
        self.assertEqual(lookup.t, "*int")
        [made] = calls(self.fn("names"), "list.new")
        self.assertEqual(made.t, "list[str]")

    def test_a_comparisons_operands_need_not_have_one_type(self):
        [eq] = calls(self.fn("same"), "eq.pair")
        self.assertEqual([a.t for a in eq.a[:2]], ["*list[int]", "*list[str]"])
        self.assertEqual(rtsig("eq")[1:3], ["*T", "*U"])

    def test_a_result_that_no_operand_types_takes_its_builders_type(self):
        [box] = calls(self.fn("boxed"), "ubox")[:1]
        self.assertEqual(box.t, "union[int,str]")
        [keys] = calls(self.fn("keyed"), "list.new")
        self.assertEqual(keys.t, "list[int]")

    def test_a_class_named_as_a_variable_is_a_class(self):
        # (list[T] of class T is no signature's list[T]: an instance keeps it)
        [append] = calls(self.fn("objects"), "list.append")
        self.assertEqual([a.t for a in append.a], ["list[T]", "*T"])
        [made] = calls(self.fn("objects"), "list.new")
        self.assertEqual(made.t, "list[T]")
        # (exc.obj's R is the type its builder gives, here class R)
        [obj] = calls(self.fn("caught"), "exc.obj")
        self.assertEqual(obj.t, "R")
        self.assertEqual(rt_instance_error(obj, rtsig("exc.obj")), "")

    def test_a_result_that_may_hold_either_operands_items_has_their_join(self):
        # (CPython's list + list, set | set, & and ^ may hold ys's and b's Base objects; a - b only
        # a's Derived ones)
        fn = self.fn("joined")
        for name, want in (("list.add", "list[Base]"), ("set.or", "set[Base]"), ("set.and", "set[Base]"), ("set.xor", "set[Base]")):
            with self.subTest(op=name):
                [op] = calls(fn, name)
                self.assertEqual(op.t, want)
                self.assertEqual(rt_instance_error(op, rtsig(name)), "")
        [sub] = calls(fn, "set.sub")
        self.assertEqual(sub.t, sub.a[0].t)

    def test_a_lookup_that_may_miss_returns_an_optional(self):
        # (d.get(k) is None for a missing key: the slot's type says so)
        [get] = calls(self.fn("maybe"), "dict.get")
        self.assertEqual(get.t, "*opt[str]")
        self.assertEqual([a.t for a in get.a], ["dict[str,str]", "*str", "*opt[str]"])
        self.assertEqual(rt_instance_error(get, rtsig("dict.get")), "")

    def test_a_result_that_may_be_no_object_of_a_type_claims_none(self):
        # (pys_dyn_next returns null at the end of an iteration; pys_exc_id a user exception's
        # object)
        for name in ("dyn.next", "dyn.next_box", "exc.id"):
            with self.subTest(name=name):
                self.assertEqual(rtsig(name)[0], "%ptr")

    def test_no_variable_is_left_where_an_operand_binds_it(self):
        for name, (_, fn) in self.functions.items():
            for i in [i for b in fn.blocks for i in b.code if i.op == "rt" and i.s in ("dict.getitem", "list.append", "eq.pair")]:
                with self.subTest(function=name, op=i.s):
                    self.assertFalse(any(rt_generic(a.t) and a.t not in ("list[T]", "*T") for a in i.a), [a.t for a in i.a])
                    self.assertEqual(rt_instance_error(i, rtsig(i.s)), "")

    def test_the_verifier_rejects_a_second_type_for_a_variable(self):
        gen, fn = self.functions["look"]
        for change, message in (("result", "rt dict.getitem result needs *int, got *str"),
                                ("key", "rt operand 1 reads %t6 as *int, but it is *str")):
            with self.subTest(change=change):
                broken = deepcopy(fn)
                [lookup] = calls(broken, "dict.getitem")
                if change == "result":
                    lookup.t = "*str"  # (V is the dict's values)
                else:
                    lookup.a[1] = Val(lookup.a[1].v, "*int")  # (a key may have another type: its value's is *str)
                errors = StringIO()
                with redirect_stderr(errors), self.assertRaises(SystemExit):
                    gen.verify(broken, False)
                self.assertIn(message, errors.getvalue())

    def test_instances_are_checked_without_a_compiled_program(self):
        [lookup] = calls(self.fn("look"), "dict.getitem")
        wrong = deepcopy(lookup)
        wrong.t = "*str"
        self.assertEqual(rt_instance_error(wrong, rtsig("dict.getitem")), "rt dict.getitem result needs *int, got *str")
        self.assertIn("R", RT_VARS)


# Lookups by a key that may be None in dicts whose keys cannot be (Gen.nonekey), in a program that
# has a class V, which a type of V names.
NONE_KEYS = """
class V:
    def __init__(self) -> None:
        self.x = 1


def got(d: dict[str, int], k: str | None) -> int:
    return d.get(k, 5)


def popped(d: dict[str, float], k: str | None) -> float:
    return d.pop(k, 2.5)


def maybe(d: dict[str, int], k: str | None) -> int | None:
    return d.get(k)


def named(d: dict[str, str], k: str | None) -> str | None:
    return d.get(k)


print(got({"a": 1}, None), popped({"a": 1.0}, "a"), maybe({"a": 1}, None), named({"a": "b"}, "c"), V().x)
"""


class NoneKeyTests(unittest.TestCase):
    def test_the_phi_of_a_none_key_has_the_type_of_the_calls_instance(self):
        # (the slot that the lookup returns, or the default where the key is None: of the dict's
        # values, as the call's instance returns them, not of its signature's *V, which names
        # the class V here. compile_functions verifies each function with PYSTACHY_IRCHECK=1)
        functions = compile_functions(NONE_KEYS)
        # (d.get(k) of a dict of strs: the optional slot its builder gives, which may be None)
        for name, call, t in (("got", "dict.get", "*int"), ("popped", "dict.pop_default", "*float"),
                              ("maybe", "dict.getbox", "*opt[int]"), ("named", "dict.get", "*opt[str]")):
            with self.subTest(function=name):
                fn = functions[name][1]
                [lookup] = calls(fn, call)
                [phi] = [i for b in fn.blocks for i in b.code if i.op == "phi" and tmpname(lookup.r[0]) in [a.v for a in i.a]]
                self.assertEqual((lookup.t, phi.t), (t, t))


if __name__ == "__main__":
    unittest.main()
