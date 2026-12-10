# pystachy: dynamic-any
# In a program where a module opts in to dynamic Any, storage annotated object is Any storage:
# its values support their own operations without an isinstance() test
class Cell:
    def __init__(self, value: object) -> None:
        self.value: object = value


x: object = 5
print(x + 1, x * 2, x > 3, -x)
xs: object = [3, 1, 2]
print(len(xs), xs[0], [e for e in xs], sorted(xs))
first, *rest = xs
print(first, rest)
c = Cell("ab")
print(c.value.upper(), len(c.value), c.value * 2)
c.value = 2.5
print(c.value * 2, round(c.value))
f: object = len
print(f("abc"))
