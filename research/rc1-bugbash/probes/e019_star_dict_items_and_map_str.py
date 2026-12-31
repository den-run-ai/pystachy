def f(a, b):
    return f"{a}|{b}"

d = {"x": 1, "y": 2}
print(f(*d.items()))
print(*map(str, [1, 2, 3]), sep="+")
print(max(*map(len, ["a", "bbb", "cc"])))
