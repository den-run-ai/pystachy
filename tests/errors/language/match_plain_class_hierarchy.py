# error: class patterns require a statically known dataclass, or a class without a base, subclasses or attribute hooks whose __match_args__, if any, is a tuple of attribute names
# CPython: A 1, then B 2. A class pattern of a class hierarchy is not supported yet: the subject
# typed A may be an object of B
class A:
    def __init__(self, x: int) -> None:
        self.x = x
class B(A):
    pass
def f(a: A) -> str:
    match a:
        case B(x=x):
            return f"B {x}"
        case A(x=x):
            return f"A {x}"
    return "?"
print(f(A(1)), f(B(2)))
