class Box:
    def __init__(self) -> None:
        self.xs = []
        self.ys = []


def run(b, flag):
    for y in b.ys:
        print(y)

    if isinstance(flag, str):
        (b if b.xs.append(1) is None else b).ys.append(3)

    b.xs.append("ok")
    b.ys.append(4)


b = Box()
run(b, 0)
print(b.xs, b.ys)
