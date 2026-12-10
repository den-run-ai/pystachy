# An object's value searched for in a dict's keys(), values() and items() (#2052): compared with
# each in turn, as CPython's views compare them, not converted to the key, value or item type
d = {1: "a", 2: "b"}
a: object = "a"
one: object = 1
pair: object = (1, "a")
print(a in d.keys(), one in d.keys(), a in d.values(), one in d.values())
print(pair in d.items(), one in d.items(), a not in d.values())
