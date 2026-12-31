class E(Exception):
    def __init__(self, a: int) -> None:
        super().__init__()
        self.a = a

try:
    raise E(3)
except E as e:
    print(repr(e.args), repr(str(e)), e.a)
