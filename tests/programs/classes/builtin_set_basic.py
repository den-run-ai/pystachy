# A class deriving from set: its objects are sets to every operation the class does not define.
class Tags(set[str]):
    def tagged(self, t: str) -> bool:
        return t in self


t = Tags()
t.add("b")
t.add("a")
t.add("b")
print(len(t), sorted(t), bool(t), "a" in t, "z" in t, t.tagged("a"))
print(type(t).__name__, isinstance(t, set), isinstance(t, frozenset), isinstance(t, Tags))
print(issubclass(Tags, set), issubclass(Tags, frozenset), issubclass(type(t), (frozenset, set)))
t.discard("b")
t.update(["c", "d"])
print(sorted(t), t == {"a", "c", "d"}, {"a", "c", "d"} == t, t != {"a"}, t <= {"a", "c", "d", "e"}, t < {"a"})
u = t | {"x"}
print(type(u).__name__, sorted(u), sorted(t - {"a"}), sorted(t & {"a", "c", "q"}), sorted(t ^ {"a", "q"}))
v = t.copy()
w = t.union({"y"})
print(type(v).__name__, type(w).__name__, sorted(w), v is t)
e = Tags()
print(repr(e), str(e), bool(e), len(e))
one = Tags(["solo"])
print(repr(one), str(one), f"{one}")
for x in sorted(t):
    print(x)
print(sorted(x.upper() for x in t), [x for x in sorted(t) if x != "a"])
print(t.issubset({"a", "c", "d"}), t.issuperset({"a"}), t.isdisjoint({"q"}))
t.remove("a")
print(sorted(t), t.pop() in {"c", "d"}, len(t))
t.clear()
print(len(t), t == set(), repr(t))
