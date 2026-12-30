# error: cannot infer the type of class attribute 'current'; annotate it (current: T = ...)
# A store through the class (Reg.current = v) of a value guess does not type, here an unannotated
# parameter's, would type the class's own value: rejected.
class Reg:
    current = None


def make(v):
    Reg.current = v


make(3)
print(Reg.current)
