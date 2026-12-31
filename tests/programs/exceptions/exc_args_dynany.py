# pystachy: dynamic-any
# e.args in a module that opts in to dynamic Any: its items are Any values
from typing import Any


def parse(s: str) -> int:
    if not s.isdigit():
        raise ValueError("not a number", s, len(s))
    return int(s)


for s in ["12", "ab", "x"]:
    try:
        print(parse(s))
    except ValueError as e:
        msg, text, n = e.args
        print(msg.upper(), text * 2, n + 1)
        first: Any = e.args[0]
        print(first.split())

try:
    {"a": 1}["b"]
except KeyError as e:
    print(e.args[0].upper())

import sys

codes: list[Any] = [None, 0, "bye", (1, 2), 3.5]
for code in codes:
    try:
        sys.exit(code)
    except SystemExit as x:
        print(repr(code), x.args)
