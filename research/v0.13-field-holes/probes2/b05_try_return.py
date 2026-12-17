class B:
    def __init__(self):
        self.xs = []


def put(b, x):
    b.xs.append(x)


def run(b: B):
    print(b.xs)
    try:
        put(b, 9007199254740993)
        return
    finally:
        print(int(b.xs[0]))
    b.xs.append(2.5)


run(B())
