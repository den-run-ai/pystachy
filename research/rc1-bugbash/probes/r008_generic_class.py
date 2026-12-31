from typing import Generic, TypeVar

T = TypeVar("T")

class Box(Generic[T]):
    def __init__(self, v: T) -> None:
        self.v = v
    def get(self) -> T:
        return self.v
    def map_len(self) -> int:
        return len(str(self.v))

print(Box(5).get() + 1, Box("ab").get().upper(), Box([1, 2]).map_len())
