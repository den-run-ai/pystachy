# reprlib (CPython's module, adapted: lib/reprlib.py): reprlib.repr() and Repr of strs, ints,
# floats, tuples, lists, sets, frozensets, dicts, deques, arrays, nested containers and objects
# with and without a __repr__ (also one that raises), with CPython's size limits; Repr's keyword
# arguments and attributes (maxlevel, the max* sizes, fillvalue, indent as an int or a str, and its
# errors), a Repr subclass's override of repr_int() and repr_str(), and recursive_repr() of a
# function
import reprlib
from array import array
from collections import deque
from reprlib import Repr, recursive_repr

r = reprlib.repr
print(r("abc"), r("abcdefghijklmnop"))
s = "a" * 30 + "b" * 30
print(r(s), r(s) == repr(s)[:13] + "..." + repr(s)[-14:])
s = "\"" * 30 + "'" * 100
print(r(s), r("\"'") == repr("\"'"))
print(r(()), r((1,)), r((1, 2, 3)), r((1, 2, 3, 4, 5, 6)), r((1, 2, 3, 4, 5, 6, 7)))
noints: list[int] = []
print(r(noints), r([1]), r([1, 2, 3, 4, 5, 6]), r([1, 2, 3, 4, 5, 6, 7]))
empty: set[int] = set()
print(r(empty), r({1}), r({1, 2, 3, 4, 5, 6}), r({7, 1, 2, 3, 4, 5, 6}))
print(r(frozenset(empty)), r(frozenset({1})), r(frozenset([1, 2, 3, 4, 5, 6, 7])))
print(r(deque([1, 2, 3, 4, 5, 6, 7])), r(deque(["x"])))
print(r(array('i')), r(array('i', [1, 2, 3, 4, 5])), r(array('i', [1, 2, 3, 4, 5, 6])), r(array('d', [1.5, 2.0])))
print(r([array('b', [1]), array('b', [1, 2, 3, 4, 5, 6, 7])]), Repr(maxarray=2).repr(array('h', [1, 2, 3])))
d = {"alice": 1, "bob": 2, "charles": 3, "dave": 4}
nothing: dict[str, int] = {}
print(r(nothing), r(d))
d["arthur"] = 1
print(r(d))
print(r(123), r(1.0 / 3), r(-5), r(True), r(None), r(10 ** 18), r(-(10 ** 18)))
deep6: list[list[list[list[list[list[list[int]]]]]]] = [[[[[[[]]]]]]]
deep7: list[list[list[list[list[list[list[list[int]]]]]]]] = [[[[[[[[]]]]]]]]
print(r(deep6), r(deep7), r([[[[[[[1]]]]]]]))
t6 = ((((((),),),),),)
print(r(t6), r((t6,)), r({t6: t6}))
print(r({1: [1, 2, 3, 4, 5, 6, 7], 2: [8]}), r([{"a": (1, 2)}, {"b": (3, 4)}]))
print(r("x" * 29), r("x" * 30), r("x" * 31))


class ClassWithRepr:
    def __init__(self, s: str) -> None:
        self.s = s

    def __repr__(self) -> str:
        return "ClassWithRepr(%r)" % self.s


class ClassWithFailingRepr:
    def __repr__(self) -> str:
        raise Exception("This should be caught by Repr.repr_instance")


class Plain:
    pass


print(r(ClassWithRepr("a")))
long = ClassWithRepr("x" * 1000)
print(r(long), r(long) == repr(long)[:13] + "..." + repr(long)[-14:])
failing = r(ClassWithFailingRepr())
print(failing.startswith("<ClassWithFailingRepr instance at 0x"), failing.endswith(">"))
plain = r(Plain())
print(plain[:14], plain[-1], len(plain) <= 30, "..." in plain)

# Repr's settings: keyword arguments, attributes, fillvalue, and indent as an int or a str
r1 = Repr()
print(r1.maxlevel, r1.maxtuple, r1.maxlist, r1.maxarray, r1.maxdict, r1.maxset, r1.maxfrozenset,
      r1.maxdeque, r1.maxstring, r1.maxlong, r1.maxother, r1.fillvalue, r1.indent)
r2 = Repr(maxlevel=101, maxtuple=102, maxlist=103, maxdict=105, maxstring=109, maxother=111, fillvalue="x" * 3)
print(r2.maxlevel, r2.maxtuple, r2.maxlist, r2.maxdict, r2.maxstring, r2.maxother, r2.fillvalue)
r3 = Repr()
r3.maxtuple = 2
print(r3.repr((1, 2, 3)))
r3.fillvalue = "+++"
print(r3.repr((1, 2, 3)), r3.repr("a" * 40))
r4 = Repr(maxlevel=2, maxstring=10, fillvalue="+")
print(r4.repr([[[1], [2]], [[3]]]), r4.repr(["abcdefghijklmnopq"]))
r5 = Repr(maxlong=10)
print(r5.repr(123456789012345), r5.repr(-12345))
example = [[1, 2], [], [3]]
nested: dict[str, dict[str, list[str]]] = {"a": {"b": ["spam", "eggs"]}, "c": {}, "d": {"e": []}}
for indent in (0, 1, 4):
    print(Repr(indent=indent).repr(example), Repr(indent=indent).repr(nested))
for text in ("", "-->", "....", "\t"):
    r6 = Repr()
    r6.indent = text
    print(r6.repr(example), r6.repr(nested), r6.repr((1, "x")))
r7 = Repr(indent=2, maxlevel=2)
print(r7.repr([[[[4]]], [[[5]]]]))
for bad in (-1, -4):
    r8 = Repr()
    r8.indent = bad
    try:
        r8.repr(example)
    except ValueError as e:
        print("ValueError", e)


class MyRepr(Repr):
    def repr_int(self, obj: int, level: int) -> str:
        return "<int>"

    def repr_str(self, obj: str, level: int) -> str:
        return obj.upper()


mine = MyRepr(maxlist=1)
print(mine.repr([1, 2]), mine.repr("s"), mine.repr({"k": 3}), mine.repr(True), mine.repr(ClassWithRepr("q")))


class Node:
    def __init__(self, name: str) -> None:
        self.name = name
        self.children: list[Node] = []


def show(node: Node) -> str:
    return "<" + node.name + ": " + ", ".join([shown(c) for c in node.children]) + ">"


def show_plus(node: Node) -> str:
    return "<" + node.name + ": " + ", ".join([shown_plus(c) for c in node.children]) + ">"


shown = recursive_repr()(show)
shown_plus = recursive_repr("+++")(show_plus)
top = Node("top")
top.children.append(top)
top.children.append(Node("leaf"))
top.children.append(top)
print(shown(top), shown_plus(top), shown.__name__)
