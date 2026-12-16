# error: P() accepts 0 positional sub-patterns (1 given)
# CPython raises this TypeError where the match runs: a class without __match_args__ takes keywords
class P:
    def __init__(self, x: int) -> None:
        self.x = x
match P(1):
    case P(x):
        print(x)
