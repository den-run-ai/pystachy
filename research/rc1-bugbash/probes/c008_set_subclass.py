class Tags(set):
    def label(self):
        return ",".join(sorted(self))

t = Tags(["b", "a"])
t.add("c")
t |= {"d"}
print(t.label(), len(t), "a" in t, isinstance(t, set))
t.discard("a")
print(t.label(), sorted(t - {"b"}))
