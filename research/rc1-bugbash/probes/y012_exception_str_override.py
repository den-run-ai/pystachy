class E(Exception):
    def __init__(self, code: int) -> None:
        super().__init__(code)
        self.code = code
    def __str__(self) -> str:
        return f"E[{self.code}]"

try:
    raise E(7)
except E as e:
    print(e, repr(e), e.args, f"{e}")
