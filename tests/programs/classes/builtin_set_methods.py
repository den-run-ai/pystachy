# Methods of a class deriving from set: its own methods, overrides that reach set's through
# super() or set.m(self, ...), properties, class attributes, and type() of its objects.
class Registry(set[str]):
    kind = "registry"

    def __init__(self, owner: str) -> None:
        super().__init__()
        self.owner = owner
        self.added = 0

    def add(self, name: str) -> None:
        self.added += 1
        super().add(name.lower())

    def discard(self, name: str) -> None:
        set.discard(self, name.lower())

    def __contains__(self, name: object) -> bool:
        return isinstance(name, str) and super().__contains__(name.lower())

    def __len__(self) -> int:
        return super().__len__()

    def __repr__(self) -> str:
        return f"Registry[{self.owner}]({', '.join(sorted(self))})"

    @property
    def size(self) -> int:
        return len(self)

    def merged(self, other: set[str]) -> set[str]:
        return self | other

    def names(self) -> list[str]:
        return sorted(x for x in self)

    def empty(self) -> bool:
        return not self


r = Registry("me")
r.add("Alpha")
r.add("BETA")
r.add("alpha")
print(r, str(r), r.added, r.size, len(r), "ALPHA" in r, "gamma" in r, 3 in r)
r.discard("Beta")
print(repr(r), r.names(), r.empty(), Registry("x").empty(), Registry.kind, r.kind)
print(sorted(r.merged({"z"})), type(r.merged({"z"})).__name__, type(r) is Registry, type(r).__name__, r.__class__.__name__)
r.update(["Mixed"])
print(sorted(r), r.issuperset({"alpha"}), f"{r!r}", "-".join(sorted(r)))
print(list(enumerate(sorted(r))), any(x == "alpha" for x in r), all(len(x) > 3 for x in r), min(r), max(r))


class Pair(set[int]):
    def __eq__(self, other: object) -> bool:
        return isinstance(other, Pair) and len(self) == len(other)

    def __hash__(self) -> int:
        return len(self)


p = Pair([1, 2])
q = Pair([3, 4])
print(p == q, p == {1, 2}, p != q, p != {1, 2}, {1, 2} == p, hash(p), p <= {1, 2, 3})
u = p | q
print(type(u).__name__, sorted(u), sorted(p & {1}), sorted(p - q), sorted(p ^ {2, 9}))
