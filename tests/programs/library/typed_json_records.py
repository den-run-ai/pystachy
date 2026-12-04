import sys

# The recorder runs from the repository root. Only CPython needs the twin on its path.
if sys.implementation.name == "cpython":
    sys.path.insert(0, "tools/rt_cpython")

from dataclasses import dataclass
from pystachy_json import decode


@dataclass
class Item:
    name: str
    amount: int


@dataclass(frozen=True, kw_only=True)
class Report:
    items: list[Item]
    score: float | None
    flags: dict[str, bool]


@dataclass
class Empty:
    pass


text = '{"flags":{"ok":true,"bad":false},"score":-0,"items":[{"amount":3,"name":"héllo"},{"name":"\\ud83d\\ude03","amount":-2}]}'
report = decode(text, Report)
print(report)
print(report.items[0].name, report.items[1].amount, report.score, report.flags)
print(decode('{"items":[],"score":null,"flags":{}}', Report))
print(decode('{}', Empty))
print(decode('[1,-2,0,9223372036854775807,-9223372036854775808]', list[int]))
print(decode('[[1,2],[],[3]]', list[list[int]]))
print(decode('{"b":[1.5,2,-0,9223372036854775808],"a":[]}', dict[str, list[float]]))
print(decode('[null,"a\\nb","\\ud800"]', list[str | None]))
print(decode('null', None), decode('true', bool), decode('"\\u0061"', str))
print(decode('{"a":null,"b":null}', dict[str, None]))
print(decode('[null,2]', list[int | None]), decode('{"a":null,"b":2}', dict[str, int | None]))
print(decode('null', list[int] | None), decode('[4]', list[int] | None))
first = decode('[{"name":"one","amount":1}]', list[Item])
second = decode('[{"name":"two","amount":2}]', list[Item])
first[0].amount = 9
first.append(Item("three", 3))
print(first, second)
