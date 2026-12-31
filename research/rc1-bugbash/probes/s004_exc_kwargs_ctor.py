class E(Exception):
    def __init__(self, msg: str, *, code: int = 0) -> None:
        super().__init__(msg)
        self.code = code

try:
    raise E("bad", code=5)
except E as e:
    print(e.args, e.code, str(e))
