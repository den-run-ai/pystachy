# pystachy: dynamic-any
# json.dumps(indent=...) of Any values: each item of a list, tuple or dict on its own line, as
# CPython writes them. Covers displays, decoded documents, tuples, keys that are not str,
# skipkeys (a dict that writes no entry stays {}), sort_keys, separators, default() and the
# errors that indent does not change.
import json
from typing import Any


class Point:
    def __init__(self, x: int, y: int) -> None:
        self.x = x
        self.y = y


def encode(o: Any) -> Any:
    if isinstance(o, Point):
        return {"x": o.x, "y": [o.y]}
    if isinstance(o, set):
        return sorted(o)
    raise TypeError("no")


def show(label: str, text: str) -> None:
    print(label, len(text), text.count("\n"))
    print(text)


doc: Any = json.loads('{"name": "caf\\u00e9", "tags": ["a", "b"], "empty": [], "none": {},'
                      ' "deep": {"xs": [1, [2, [], {}], {"k": null}], "ok": true, "ratio": 0.5}}')
show("two", json.dumps(doc, indent=2))
show("sorted", json.dumps(doc, indent=4, sort_keys=True))
show("zero", json.dumps(doc, indent=0))
show("negative", json.dumps(doc, indent=-1))
show("tab", json.dumps(doc, indent="\t", ensure_ascii=False))
show("separators", json.dumps(doc, indent=1, separators=(" ,", " = ")))
show("none", json.dumps(doc, indent=None))

report = {"lines": 3, "errors": ["a", "b"], "ok": False, "ratio": 0.6, "pair": (1, "two"), "nothing": None, "nested": {"e": [], "t": ()}}
show("display", json.dumps(report, indent=2))
show("display sorted", json.dumps(report, indent=2, sort_keys=True))
keys: dict[Any, Any] = {1: "int", 2.5: "float", True: "bool", None: "none", "s": [1, 2]}
show("keys", json.dumps(keys, indent=2))
odd: dict[Any, Any] = {(1, 2): "skipped", "kept": [1], (3,): {"x": 1}}
show("skip", json.dumps(odd, indent=2, skipkeys=True))
only: dict[Any, Any] = {(1, 2): "skipped", (3,): [1]}
show("skip all", json.dumps(only, indent=2, skipkeys=True))
show("skip all nested", json.dumps([only, {"a": only}], indent=2, skipkeys=True))
show("default", json.dumps({"p": Point(1, 2), "s": {3, 1, 2}, "ps": [Point(3, 4)]}, indent=2, default=encode))
top: Any = Point(5, 6)
show("default top", json.dumps(top, indent=1, default=encode))

for value in [[], {}, (), [[]], [{}], [()], {"a": []}, None, 1.5, "x", [1], {"a": 1}, [[[[]]]], ([1, 2], (3,), [])]:
    item: Any = value
    out = json.dumps(item, indent=2)
    print(repr(out))

chosen: list[Any] = [2, ">", 0, "", None]
for indent in chosen:
    print(repr(json.dumps([1, {"a": (True,)}], indent=indent)))

try:
    json.dumps({"bad": {1, 2}}, indent=2)
except TypeError as error:
    print("TypeError", error)
try:
    json.dumps({(1, 2): 1}, indent=2)
except TypeError as error:
    print("TypeError", error)
loop: list[Any] = [1]
loop.append(loop)
try:
    json.dumps(loop, indent=2)
except ValueError as error:
    print("ValueError", error)
back: Any = json.loads(json.dumps(doc, indent=3))
print(back == doc)
