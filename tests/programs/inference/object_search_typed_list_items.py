# An item of a list of objects, or a value of a dict of objects, searched for in a typed list by
# index(), count() and remove(): each item is compared with the value, which is not converted to
# the item type (a str, a float or True, or None, as CPython compares them)
objs: list[object] = ["2", 2.0, True, None]
named: dict[str, object] = {"text": "3", "float": 3.0, "flag": False}


class Box:
    def __init__(self) -> None:
        self.items: list[object] = [1.0, "1"]


box = Box()
xs = [0, 1, 2, 3]
for i in range(len(objs)):
    print(xs.count(objs[i]), objs[i] in xs)
    try:
        print(xs.index(objs[i]))
    except ValueError as error:
        print("ValueError", error)
for key in ["text", "float", "flag"]:
    print(key, xs.count(named[key]))
print(xs.count(box.items[0]), xs.count(box.items[1]))
names = ["a", "2"]
print(names.count(objs[0]), names.index(objs[0]))
ys = [0.0, 1.0, 2.0]
ys.remove(objs[2])
print(ys)
try:
    ys.remove(objs[0])
except ValueError as error:
    print("ValueError", error)
