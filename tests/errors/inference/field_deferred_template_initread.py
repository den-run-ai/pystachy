# error: cannot infer the type of field 'z' here, before the program assigns it
# A field of a class template's specialization that its __init__ reads, through a method,
# before it assigns it: CPython raises AttributeError there.
class P:
    def __init__(self, v):
        self.show()
        w = v
        self.z = w

    def show(self):
        print(self.z)

    def __repr__(self):
        return "P(%s)" % (self.z,)

print(P(1))
