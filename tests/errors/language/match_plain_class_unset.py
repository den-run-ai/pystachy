# error: class pattern attribute 'x' requires an initialized plain field
# CPython: 1. An attribute that an object may lack (a failed getattr() is no match) is not supported yet
class P:
    __match_args__ = ("x",)
    def __init__(self, x: int, flag: bool) -> None:
        if flag:
            self.x = x
match P(1, True):
    case P(x):
        print(x)
