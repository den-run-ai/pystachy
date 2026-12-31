from dataclasses import dataclass, field

@dataclass
class Rect:
    w: int
    h: int
    area: int = field(init=False)
    def __post_init__(self) -> None:
        self.area = self.w * self.h

print(Rect(3, 4), Rect(3, 4).area)
