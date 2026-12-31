def f(a, b=5, *, c=7):
    return a + b + c

xs = [1]
ys = [1, 2]
print(f(*xs), f(*ys), f(*ys, c=0))
