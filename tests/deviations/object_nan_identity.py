# A NaN boxed into storage annotated object, where no module opts in to dynamic Any, is a new
# object each time (docs/language/compatibility.md, NaN identity): CPython finds the same NaN in t
# and l, so it prints 1 True True. A NaN that is already an object value keeps its box, and is
# found as in CPython
x = float("nan")
t: tuple[object, ...] = (x, 1)
l: list[object] = [x]
print(t.count(x), x in l, [x] == l)
o: object = float("nan")
u: tuple[object, ...] = (o, 2)
m: list[object] = [o]
print(u.index(o), o in m, m.count(o))
