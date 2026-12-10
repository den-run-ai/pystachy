# Once a Stack is stored as a value of one dict[str, list[int]], every dict whose values are
# list[int] holds Stack | list[int] values (#1804). Each way of making such a dict boxes the
# values it adds, as a list's maker boxes its items.
class Stack(list[int]):
    pass


sink: dict[str, list[int]] = {}


def widen() -> None:
    sink["s"] = Stack([9])


def names(d: dict[str, list[int]]) -> list[str]:
    return [type(v).__name__ for v in d.values()]


widen()
shown = {"a": [1]}
shown["b"] = Stack([2])
print(names(shown), shown)
made = {k: [i] for i, k in enumerate("ab")}
made["c"] = Stack([3])
print(names(made), made)
keys = dict.fromkeys(["a"], [0])
keys["b"] = Stack([4])
print(names(keys), keys)
refined = {}
refined["a"] = [5]
refined["b"] = Stack([6])
print(names(refined), refined)
