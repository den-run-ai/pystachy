def make(v: int):
    class Box:
        def __init__(self, v: int) -> None:
            self.v = v
        def __eq__(self, o: object) -> bool:
            return type(o) is type(self) and o.v == self.v
    return Box(v)

print(make(1) == make(1), make(1) == make(2))
