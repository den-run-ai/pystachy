# error: parameter 'v' of E.__init__() needs a type annotation: it is passed int here and bool at
# (True stays a bool: no int parameter takes it without an annotation)
class E(Exception):
    def __init__(self, v):
        self.v = v


a = E(True)
b = E(3)
print(a.v, b.v)
