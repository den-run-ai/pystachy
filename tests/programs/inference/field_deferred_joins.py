# A field typed by its first compiled store (int) joins the float and str that later stores give it.
def pick(k):
    return k * 2


class B:
    def __init__(self):
        self.v = pick(1)

    def later(self):
        self.v = "s"


def f(b):
    b.v = 2.5


b = B()
print(b.v)
f(b)
print(b.v)
b.later()
print(b.v)
