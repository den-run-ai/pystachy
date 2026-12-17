# A class-body alias of a method in a class template is specialized with the method.
class P:
    def __init__(self, a, b):
        self.a = a
        self.b = b

    def __add__(self, o):
        return P(self.a + o.a, self.b + o.b)

    __radd__ = __add__

    def total(self):
        return self.a + self.b

    sum_ = total


p = P(1, 2)
q = P(3.5, 4.5)
print((p + p).total(), (q + q).sum_(), p.sum_())
