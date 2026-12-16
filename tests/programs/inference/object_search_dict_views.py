# An object's value searched for in a dict's values() (#2052): compared with each in turn, as
# CPython's values view compares them, not converted to the value type. A keys() or items()
# view kept in a variable is a list (docs/language/compatibility.md), searched the same way
d = {1: "a", 2: "b"}
a: object = "a"
one: object = 1
pair: object = (1, "a")
print(a in d.values(), one in d.values(), a not in d.values(), pair in d.values())
ks = d.keys()
its = d.items()
print(a in ks, one in ks, pair in its, one in its, a not in ks)
