# A missing bytes key's KeyError names the key as CPython does, b'...': d[k], d.pop(k), del d[k],
# d[k] op= v and s.remove(k), also of a tuple key that holds bytes, in str(e), repr(e) and the
# uncaught line (tables hold bytes keys as they hold strs)
d = {b"a": 1}
try:
    print(d[b"z"])
except KeyError as e:
    print(repr(e))
for op in ["pop", "del", "aug"]:
    try:
        if op == "pop":
            d.pop(b"z")
        elif op == "del":
            del d[b"z"]
        else:
            d[b"z"] += 1
    except KeyError as e:
        print(op, repr(e), str(e))
s = {b"p"}
try:
    s.remove(b"q")
except KeyError as e:
    print("remove", repr(e))
t = {(b"p", 1): 0}
try:
    print(t[(b"p", 2)])
except KeyError as e:
    print("tuple", repr(e))
print(d[b"a"], d.pop(b"a"), len(d), t[(b"p", 1)])
words = {"z": 1}
try:
    print(words["y"])
except KeyError as e:
    print("str", repr(e))
print(d[b"gone"])
