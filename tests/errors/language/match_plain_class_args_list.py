# error: class patterns require a statically known dataclass, or a class without a base, subclasses or attribute hooks whose __match_args__, if any, is a tuple of attribute names
# CPython raises TypeError: P.__match_args__ must be a tuple (got list)
class P:
    __match_args__ = ["x"]
    def __init__(self, x: int) -> None:
        self.x = x
match P(1):
    case P(x):
        print(x)
