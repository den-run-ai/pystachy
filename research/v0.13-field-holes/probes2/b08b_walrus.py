class B:
    def __init__(self):
        self.xs = []


a = B()
b = B()
receiver = a
receiver.xs.append(7 if (receiver := b) is b else 8)
print(a.xs)
print(b.xs)
