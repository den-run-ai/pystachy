t = "{0[1]}-{1[k]}"
try:
    print(t.format([1, 2], {"k": "v"}))
except NotImplementedError:
    print("NotImplementedError")
