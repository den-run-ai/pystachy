class B:
    def __init__(self):
        self.xs = []


def put(b, v):
    b.xs.append(v)


a = B()
b = B()
put(a, 1.5)
put(b, 9007199254740993)
print(a.xs, b.xs)
