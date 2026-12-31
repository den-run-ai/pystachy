from dataclasses import dataclass

@dataclass(frozen=True)
class Pt:
    x: int
    y: int

s = {Pt(1, 2), Pt(1, 2), Pt(2, 1)}
print(len(s), Pt(1, 2) in s)
try:
    Pt(1, 2).x = 3
except Exception as e:
    print(type(e).__name__)
