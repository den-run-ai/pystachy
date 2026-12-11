# A call's object result searched for in a typed list by index(), count() or remove() is
# converted to the item type (docs/language/compatibility.md, object values): where it holds
# another type, that raises TypeError, while CPython compares it with each item and prints 0, 2
# and the ValueError. A variable, a field or an item of a list or dict of objects is compared as
# CPython does, as is the call's result searched for with in
objs: list[object] = ["2", 2.0]


def get(i: int) -> object:
    return objs[i]


xs = [0, 1, 2, 3]
print(get(0) in xs, get(1) in xs)
try:
    print(xs.count(get(0)))
except TypeError as error:
    print("TypeError", error)
try:
    print(xs.index(get(1)))
except TypeError as error:
    print("TypeError", error)
try:
    xs.remove(get(0))
except (TypeError, ValueError) as error:
    print(type(error).__name__, error)
value = get(0)
print(xs.count(value), xs.index(objs[1]))
