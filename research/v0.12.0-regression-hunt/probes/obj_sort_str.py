xs: list[object] = [3, 1, 2]
print(sorted(xs, key=lambda o: str(o)), str(xs), repr(xs), xs[::-1])
ys: list[object] = ["b", "a"]
print(sorted(ys, key=str), max(ys, key=str))
