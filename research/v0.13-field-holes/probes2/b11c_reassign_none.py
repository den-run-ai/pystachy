class B:
    def __init__(self):
        self.xs = []


b = B()
b.xs = [None]
b.xs.append(7)
print(b.xs[0] is None, b.xs)
