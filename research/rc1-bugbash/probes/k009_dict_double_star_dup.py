base = {"a": 1}
try:
    d = dict(**base, a=2)
    print(d)
except TypeError as e:
    print("TypeError", e)
