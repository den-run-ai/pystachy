import reprlib
r = reprlib.Repr(maxlist=2, fillvalue="~")
print(r.repr([1, 2, 3, 4]))
r2 = reprlib.Repr(indent=2)
print(r2.repr([1, [2, 3]]))
