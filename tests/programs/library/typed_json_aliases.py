import sys

# The recorder runs from the repository root. Only CPython needs the twin on its path.
if sys.implementation.name == "cpython":
    sys.path.insert(0, "tools/rt_cpython")

import dataclasses as dc
import pystachy_json as tj
from pystachy_json import decode as read, decode as another


@dc.dataclass
class Entry:
    number: int

    def double(self) -> int:
        return self.number * 2


@dc.dataclass
class key:
    r: int


@dc.dataclass
class optional:
    amount: int


calls = 0


def text() -> str:
    global calls
    calls += 1
    return '{"number":7}'


def load() -> Entry:
    return read(text(), Entry)


def other(text: str, schema: int) -> int:
    return len(text) + schema


def local(read) -> int:
    return read("local", 3)


print(load().double(), calls)
print(tj.decode(text(), Entry), calls)
print(local(other))
_pys_json = "collision"
print(read('false', bool), _pys_json)
print(read('{"r":1}', key))
print(another('{"amount":2}', optional | None), another('null', optional | None))
