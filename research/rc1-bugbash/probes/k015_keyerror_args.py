d = {"a": 1}
try:
    d["zz"]
except KeyError as e:
    print(e.args, repr(e), str(e))
try:
    {}[(1, 2)]
except KeyError as e:
    print(e.args)
