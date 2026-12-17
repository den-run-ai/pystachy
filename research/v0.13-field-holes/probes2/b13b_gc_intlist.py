class B:
    def __init__(self):
        self.by = {}


def fill(b: B):
    b.by["key"] = [17, 23]


b = B()
fill(b)
t = 0
for i in range(20000):
    temporary = [i]
    t += temporary[0]
print(b.by["key"][1], t)
