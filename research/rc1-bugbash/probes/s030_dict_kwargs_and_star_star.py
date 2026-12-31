base = {"a": 1}
extra = {"b": 2}
print(dict(**base, **extra), dict(base, **extra), dict(**base, c=3))
try:
    dict(**base, **{"a": 9})
except TypeError as e:
    print("TypeError", e)
