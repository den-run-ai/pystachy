# pystachy: python-int
def f():
    xs = [2**70, 1]
    xs.append(0.5)
    return xs

try:
    print(f())
except Exception as e:
    print(type(e).__name__)
