class B:
    def __init__(self):
        self.xs = []


def reset(b):
    b.xs.append(1)
    b.xs = []
    junk = [str(i) for i in range(200)]
    b.xs.append(2)
    return 3 + len(junk) * 0


b = B()
b.xs.append(reset(b))
print(b.xs)
