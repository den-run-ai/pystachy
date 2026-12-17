class B:
    def __init__(self):
        self.xs = []
        self.ys = []


def put(b, value):
    b.ys.append(value)


def run(b: B):
    print(b.xs)
    put(b, 9007199254740993)
    b.ys.append(2.5)
    b.xs.append(b.ys[0])
    print(int(b.ys[0]), b.xs)


run(B())
