class C:
    v = "class"

c = C()
c.v = "inst"
print(c.v)
del c.v
print(c.v)
try:
    del c.v
except AttributeError:
    print("AttributeError")
