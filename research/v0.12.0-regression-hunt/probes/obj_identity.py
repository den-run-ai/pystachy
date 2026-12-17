class A:
    pass
a = A()
xs: list[object] = [a, a, A()]
print(xs[0] is xs[1], xs[0] is xs[2], xs.index(a), xs.count(a), a in xs)
o: object = a
print(o is a, o == a, id(o) == id(a))
