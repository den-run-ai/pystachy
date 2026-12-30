# reprlib (CPython's module, adapted: lib/reprlib.py) of builtin values that Repr has no method of:
# bytes, a bytearray, a range, complex numbers, floats, None, booleans and an object of a class,
# alone and inside a list, a tuple and a dict, cut to maxother characters as CPython cuts them
import reprlib


class C:
    def __repr__(self) -> str:
        return "C" * 40


print(reprlib.repr(b"x" * 50), reprlib.repr(b"short"), reprlib.repr(bytearray(b"y" * 50)))
print(reprlib.repr(range(100)), reprlib.repr(complex(1, 2)), reprlib.repr(3.5), reprlib.repr(None))
print(reprlib.repr(True), reprlib.repr(C()), reprlib.repr(frozenset(range(30))))
print(reprlib.repr([b"a" * 40, b"b"]), reprlib.repr((b"c" * 30,)), reprlib.repr({1: b"d" * 30}))
r = reprlib.Repr(maxother=10)
print(r.repr(b"0123456789abcdef"), r.repr(C()), r.repr(2.5j))
