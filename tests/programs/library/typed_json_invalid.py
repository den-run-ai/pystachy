import sys

# The recorder runs from the repository root. Only CPython needs the twin on its path.
if sys.implementation.name == "cpython":
    sys.path.insert(0, "tools/rt_cpython")

from dataclasses import dataclass
from pystachy_json import decode


@dataclass
class Record:
    name: str
    count: int


for text in ("", " ", "-", "true", "null", '"1"', "1.5", "1e1", "01", "1.", "1e+", "1 2", "9223372036854775808", "-9223372036854775809", "9" * 5000):
    try:
        print("accepted int", decode(text, int))
    except (ValueError, OverflowError) as exc:
        print(type(exc).__name__, str(exc))
for text in ("NaN", "Infinity", "-Infinity", "1e999", "true", '"1"', "-"):
    try:
        print("accepted float", decode(text, float))
    except ValueError as exc:
        print(type(exc).__name__, str(exc))
for text in ("{}", "[", "[1,]", "[1 2]", "[true]", "[1] false", "\ufeff[1]"):
    try:
        print("accepted list", decode(text, list[int]))
    except ValueError as exc:
        print(type(exc).__name__, str(exc))
for text in ('{}', '{"name":"é"}', '{"name":"é","count":true}', '{"name":"a","count":1,"extra":2}', '{"name":"a","count":1,"count":2}', '{"name":"a","count":1,"co\\u0075nt":2}', '{"name":"a","count":1,}', '{"name" "a","count":1}', '{"name":"a\\q","count":1}', '{"name":"a","count":1', '{"count":1,0:2}', '{"name":"a","count":1} {}'):
    try:
        print("accepted record", decode(text, Record))
    except ValueError as exc:
        print(type(exc).__name__, str(exc))
for text in ('{"é":1,"é":2}', '{"a":1,"\\u0061":2}', '{"a":1,}', '{"a":false}'):
    try:
        print("accepted dict", decode(text, dict[str, int]))
    except ValueError as exc:
        print(type(exc).__name__, str(exc))
