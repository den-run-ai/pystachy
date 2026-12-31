class Key(frozenset):
    def show(self):
        return "|".join(sorted(self))

k = Key({"x", "y"})
print(k.show(), len(k), "x" in k, isinstance(k, frozenset))
d = {k: 1}
print(d[Key({"y", "x"})])
