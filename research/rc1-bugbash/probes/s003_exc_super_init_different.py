class E(ValueError):
    def __init__(self, a: int, b: str) -> None:
        super().__init__(f"{b}={a}")

try:
    raise E(1, "k")
except ValueError as e:
    print(e.args, e)
