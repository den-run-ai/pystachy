class B:
    def __init__(self):
        self.xs = []


b = B()
for i in range(20):
    b.xs.append(b)
print(b.xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop() is b)
