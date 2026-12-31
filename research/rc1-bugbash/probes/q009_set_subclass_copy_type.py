class T(set):
    pass

t = T([1, 2])
c = t.copy()
print(type(c).__name__, type(t - {1}).__name__, type(t.union([3])).__name__, t == {1, 2}, isinstance(c, T))
