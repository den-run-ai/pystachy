# os.path functions that CPython implements in Python (posixpath.basename) bind to the object
# they are read through as a ClassVar, so a call raises TypeError once the arguments are
# evaluated; os.path.normpath is a builtin in CPython 3.13 and is called unbound (#2120).
# os.fsdecode and os.fsencode are Python functions too.
import os
import os.path
from os.path import dirname
from typing import Callable, ClassVar


def arg(s: str) -> str:
    print("arg", s)
    return s


class H:
    base: ClassVar[Callable[[str], str]] = os.path.basename
    up: ClassVar[Callable[[str], str]] = dirname
    norm: ClassVar[Callable[[str], str]] = os.path.normpath
    same: ClassVar[Callable[[str, str], bool]] = os.path.samefile
    dec: ClassVar[Callable[[str], str]] = os.fsdecode
    enc: ClassVar[Callable[[str], bytes]] = os.fsencode


h = H()
print(H.base("a/b"), H.up("a/b"), H.norm("a//b"), h.norm(arg("c//d")))
print(H.dec("d"), H.enc("e"))
try:
    print(h.base(arg("x/y")))
except TypeError as e:
    print("TypeError", e)
try:
    print(h.up(arg("x/y")))
except TypeError as e:
    print("TypeError", e)
try:
    print(h.same(arg("."), arg(".")))
except TypeError as e:
    print("TypeError", e)
try:
    print(h.dec(arg("d")))
except TypeError as e:
    print("TypeError", e)
try:
    print(h.enc(arg("e")))
except TypeError as e:
    print("TypeError", e)
saved = h.base
print("read")
try:
    print(saved("p/q"))
except TypeError as e:
    print("TypeError", e)
