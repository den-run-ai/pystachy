class Stack(list[int]):
    pass


sink: dict[str, list[int]] = {}


def widen() -> None:
    sink["s"] = Stack([9])


widen()

def names(d: dict[str, list[int]]) -> list[str]:
    return [type(v).__name__ for v in d.values()]
def add(d: dict[str, list[int]], k: str, v: list[int]) -> None:
    d[k] = v
counts: dict[str, list[int]] = {}
for w in "abcab":
    counts.setdefault(w, []).append(1)
add(counts, "s", Stack([0]))
print(counts, names(counts), {k: len(v) for k, v in counts.items()})
inv = {k: v[::-1] for k, v in counts.items()}
print(inv, names(inv))
counts.update({"t": Stack([1, 1])})
print(names(counts), counts == {"a": [1, 1], "b": [1, 1], "c": [1], "s": [0], "t": [1, 1]})
