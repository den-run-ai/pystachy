class B:
    def __init__(self):
        self.xs = []


def put(b, x):
    b.xs.append(x)


def run(b: B, flag: bool):
    print(b.xs)
    if flag:
        put(b, 9007199254740993)
        return
    else:
        put(b, 9007199254740993)
        return
    b.xs.append(2.5)


b = B()
run(b, True)
print(int(b.xs[0]))
