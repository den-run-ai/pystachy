class Stack(list[int]):
    pass


sink: dict[str, list[int]] = {}


def widen() -> None:
    sink["s"] = Stack([9])


widen()
d = {"a": [1]}
d["b"] = Stack([2])
s = d["b"]
d["b"] += [3]
print(type(d["b"]).__name__, d["b"] is s, s)
t = sink["s"]
sink["s"] += [4]
print(type(sink["s"]).__name__, sink["s"] is t, t)
