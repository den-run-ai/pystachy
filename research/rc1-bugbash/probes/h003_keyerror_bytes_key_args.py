d = {b"a": 1}
try:
    d[b"zz"]
except KeyError as e:
    print(repr(e))
    try:
        print(e.args)
    except NotImplementedError:
        print("NotImplementedError")
