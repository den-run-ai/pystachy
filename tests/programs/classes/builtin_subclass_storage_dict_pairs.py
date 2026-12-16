# dict(pairs) of (str, list[int]) tuples, where every dict of list[int] values holds the family
# of a list subclass (#1804's storage by type): each value is boxed as it is inserted, not
# copied as a bare list that a read takes for a tagged item.
class Stack(list[int]):
    pass


def keep(a: list[list[int]]) -> None:
    a.append(Stack())


held: list[list[int]] = []
keep(held)
pairs = [("a", [1, 2]), ("b", [3]), ("a", [4])]
d = dict(pairs)
d["c"] = [5]
print(d["a"], d["b"], len(d), list(d), d["c"], len(held))
