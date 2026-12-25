# pystachy: dynamic-any
# A bare list, dict, set, frozenset or tuple annotation in a module that opts in to dynamic Any is
# typing's: the container of Any items (list[Any], dict[Any, Any], set[Any], frozenset[Any],
# tuple[Any, ...]). Covers parameters, returns, locals, module variables, fields, class-body
# fields, Optional and nested forms, typing's List, Dict, Set, FrozenSet and Tuple, and the
# objects that typed and Any views share.
import json
import typing
from typing import Any, Dict, FrozenSet, List, Optional, Set, Tuple


def priority(issue: dict) -> int:
    for label in issue["labels"]:
        if label.startswith("p") and label[1:].isdigit():
            return int(label[1:])
    return 9


def titles(issues: list) -> list:
    return [i["title"] for i in issues]


def index(issues: list, key: str) -> dict:
    out: dict = {}
    for i in issues:
        out.setdefault(i[key], []).append(i["id"])
    return out


def distinct(values: list) -> set:
    seen: set = set()
    for v in values:
        seen.add(v)
    return seen


def frozen(values: list) -> frozenset:
    return frozenset(values)


def pair(a: Any, b: Any) -> tuple:
    return (a, b)


def total(values: tuple) -> Any:
    t: Any = 0
    for v in values:
        t += v
    return t


def maybe(d: Optional[dict] = None, xs: list | None = None) -> str:
    return f"{d is None} {xs is None} {len(d) if d is not None else -1} {len(xs) if xs is not None else -1}"


def nested(rows: list[dict], names: Dict[str, list]) -> int:
    return len(rows) + sum(len(names[k]) for k in names)


def typed(xs: List, d: Dict, s: Set, f: FrozenSet, t: Tuple) -> str:
    return f"{len(xs)} {len(d)} {len(s)} {len(f)} {len(t)}"


def qualified(xs: typing.List, d: typing.Dict) -> int:
    return len(xs) + len(d)


class Store:
    names: list
    by_id: dict

    def __init__(self) -> None:
        self.names = []
        self.by_id = {}
        self.tags: set = set()
        self.last: tuple = ()

    def add(self, row: dict) -> None:
        self.names.append(row["title"])
        self.by_id[row["id"]] = row
        for label in row["labels"]:
            self.tags.add(label)
        self.last = (row["id"], row["title"])


doc: Any = json.loads('[{"id": 1, "title": "Crash", "labels": ["bug", "p1"], "state": "open"},'
                      ' {"id": 2, "title": "Dark mode", "labels": ["feature"], "state": "closed"},'
                      ' {"id": 3, "title": "Slow", "labels": ["perf", "p2"], "state": "open"}]')
for i in sorted(doc, key=priority):
    print(priority(i), i["title"])
print(titles(doc), index(doc, "state"))
print(sorted(distinct([3, 1, 3, 2, 1])), sorted(frozen(["b", "a", "b"])), pair(1, "two"), total((1, 2.5, 3)))
print(maybe(), maybe({"a": 1}, [1, 2]), maybe(xs=[]))
print(nested(doc, {"x": [1, 2], "y": []}), typed([1, "a"], {1: 2}, {1, 2, 3}, frozenset([4]), (1, 2, 3, 4, 5)), qualified([1], {"k": None}))

store = Store()
for row in doc:
    store.add(row)
print(store.names, sorted(store.tags), store.last, store.by_id[2]["title"], len(store.by_id))

# the same objects through the bare annotation and the Any view
shared: list = [1, "two"]
alias: Any = shared
alias.append([3])
table: dict = {"k": shared}
table["k"].append(4.5)
print(shared, alias is shared, table["k"] is shared, len(shared))
mixed: dict = {1: "int", "s": [1, 2], None: {"n": None}, (1, 2): 3.5}
print(mixed, mixed[(1, 2)], mixed[None]["n"])
items: tuple = (1, "a", None, [2])
print(items, len(items), items[1], items[-1])
empty: tuple = ()
several: set = {1, "a", 2.5}
print(empty, len(empty), len(several), 2.5 in several, "b" in several)

# a wrong container is CPython's own error where the code uses it, a TypeError here where it is stored
try:
    print(priority(doc))
except TypeError as error:
    print("TypeError")
