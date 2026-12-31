class Payload:
    def __init__(self, v: int) -> None:
        self.v = v
    def __repr__(self) -> str:
        return f"Payload({self.v})"

p = Payload(4)
try:
    raise RuntimeError(p, "msg")
except RuntimeError as e:
    print(e.args, e.args[0] is p, str(e))
