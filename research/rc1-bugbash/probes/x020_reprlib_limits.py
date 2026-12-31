import reprlib
r = reprlib.Repr()
r.maxstring = 10
r.maxdict = 2
r.maxlevel = 2
print(r.repr("abcdefghijklmnop"), r.repr({"a": 1, "b": 2, "c": 3}), r.repr([[[[1]]]]))
print(reprlib.repr(tuple(range(10))), reprlib.repr(set(range(3))), reprlib.repr(12345678901234567890 % 10**18))
