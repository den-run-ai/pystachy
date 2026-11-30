# pystachy: dynamic-any
# A builtin value's method read from Any is its bound method, as CPython's is: getattr()'s
# default is not taken, the value is callable, calls bind and raise as recv.m(...) does,
# keywords included, and == and hash() compare the method and its object, while each read
# is a new object.
from typing import Any


class C:
    def get(self) -> int:
        return 1


xs: Any = [1]
print(getattr(xs, "append", None) is None)
f = xs.append
f(2)
print(xs, callable(f), f == xs.append, f is xs.append, f != xs.extend, bool(f))
ys: Any = [1, 2]
print(ys.append == xs.append, hash(f) == hash(xs.append), type(f).__name__)
s: Any = "a,b"
g = getattr(s, "split")
print(g(","), g(), getattr(s, "nosuch", "default"))
d: Any = {"a": 1}
h = d.get
print(h("a"), h("b", 5), h("c"))
n: Any = 5
b = n.bit_length
print(b(), n.bit_length == n.bit_length)
t: Any = (1, 2, 1)
print(t.count(1), t.count == t.count, t.index(2))
srt = xs.sort
srt(reverse=True)
upd = d.update
upd({"b": 2}, c=3)
print(xs, d)
ops: list[Any] = [xs.append, xs.pop, d.keys]
ops[0](9)
print(ops[1](), list(ops[2]()), xs)
o: Any = C()
print(o.get(), getattr(o, "get") == o.get, getattr(o, "nosuch", None))
for bad in [lambda: s.replace(), lambda: srt(1), lambda: getattr(xs, "append")(1, 2)]:
    try:
        bad()
    except TypeError as error:
        print("TypeError", error)
try:
    xs.nosuch
except AttributeError as error:
    print("AttributeError", error)
