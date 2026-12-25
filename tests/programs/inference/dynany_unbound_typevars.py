# pystachy: dynamic-any
# A generic class's constructor call whose arguments bind no type variable, as Counter(),
# defaultdict(int), deque() or OrderedDict(), holds Any items in a module that opts in to dynamic
# Any (a module that does not still needs the type named: tests/errors/library/
# lib_collections_ctor_untyped.py and lib_collections_defaultdict_untyped.py).
import json
from collections import Counter, OrderedDict, defaultdict, deque
from typing import Any, Generic, TypeVar

doc: Any = json.loads('[{"user": "ann", "labels": ["bug", "p1"], "n": 4},'
                      ' {"user": "bob", "labels": ["bug"], "n": 12},'
                      ' {"user": "ann", "labels": [], "n": 7}]')

counts = Counter()
for issue in doc:
    for label in issue["labels"]:
        counts[label] += 1
    counts[issue["user"]] += 1
print(counts.most_common(2), counts["missing"], sorted(counts), sum(counts.values()))
mixed = Counter()
for key in [1, "a", 1, None, 2.5, "a", 1]:
    mixed[key] += 1
print(mixed[1], mixed["a"], mixed[None], mixed[2.5], len(mixed), mixed.most_common(1))

per_user = defaultdict(int)
for issue in doc:
    per_user[issue["user"]] += issue["n"]
print(dict(per_user), per_user["nobody"], len(per_user))
by_label = defaultdict(list)
for issue in doc:
    for label in issue["labels"]:
        by_label[label].append(issue["user"])
print(dict(by_label), sorted(by_label.keys()), by_label["none"])
nested = defaultdict(dict)
nested["a"]["x"] = 1
nested["a"][2] = [3]
print(dict(nested), "b" in nested)
ratios = defaultdict(float)
ratios["r"] += 0.5
ratios[1] += 2
print(dict(ratios))
texts = defaultdict(str)
texts["t"] += "ab"
texts["t"] += "c"
print(dict(texts), texts["u"] == "")
members = defaultdict(set)
members["s"].add(1)
members["s"].add("one")
members["s"].add(1)
print(len(members["s"]), 1 in members["s"], "two" in members["s"])

queue = deque()
queue.append(1)
queue.append("two")
queue.appendleft([3])
print(queue, len(queue), queue.popleft(), queue.pop(), list(queue))
ordered = OrderedDict()
ordered["b"] = 1
ordered[2] = "a"
ordered[None] = [1.5]
print(list(ordered.items()), dict(ordered))

T = TypeVar("T")
K = TypeVar("K")


class Box(Generic[T]):
    def __init__(self) -> None:
        self.items: list[T] = []

    def put(self, item: T) -> None:
        self.items.append(item)


class Table(Generic[K, T]):
    def __init__(self, name: str) -> None:
        self.name = name
        self.rows: dict[K, T] = {}


box = Box()
box.put(1)
box.put("s")
box.put(doc[0]["labels"])
print(box.items, len(box.items))
table = Table("t")
table.rows[1] = "one"
table.rows["two"] = 2
print(table.name, table.rows)

# what an argument does bind is still its type
typed = Counter(["a", "b", "a"])
print(typed.most_common(1), typed["a"] + 1)
words: defaultdict[str, int] = defaultdict(int)
words["w"] += 2
print(dict(words), words["w"] * 2)
