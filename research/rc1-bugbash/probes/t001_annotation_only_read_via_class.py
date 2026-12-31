class C:
    x: int
    def __init__(self) -> None:
        self.x = 5

print(C().x)
try:
    print(C.x)
except AttributeError as e:
    print("AttributeError", e)
