"""Generate class-attribute read/write sequences (v0.15 class model).

Usage: python3.13 -I genclass.py OUTDIR COUNT SEED
Writes only where Pystachy documents support: through the defining class or an instance.
"""
import os
import random
import sys

outdir, count, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
rng = random.Random(seed)
os.makedirs(outdir, exist_ok=True)

HEADER = '''class Base:
    x = 0
    y = "a"
    def get_x(self) -> int:
        return self.x
    def bump(self) -> None:
        self.x += 1
    @classmethod
    def cls_x(cls) -> int:
        return cls.x


class Sub(Base):
    y = "b"
    def get_y(self) -> str:
        return self.y


b1 = Base()
b2 = Base()
s1 = Sub()
s2 = Sub()


def show(tag: str) -> None:
    print(tag, Base.x, Sub.x, b1.x, b2.x, s1.x, s2.x, Base.y, Sub.y, b1.y, s1.y, s2.y,
          b1.get_x(), s1.get_x(), s2.get_y(), Base.cls_x(), Sub.cls_x())

'''

OPS = [
    lambda: f"Base.x = {rng.randrange(-5, 50)}",
    lambda: f"Base.x += {rng.randrange(1, 5)}",
    lambda: f'Base.y = "{rng.choice("pqrs")}"',
    lambda: f'Sub.y = "{rng.choice("tuvw")}"',
    lambda: f'Sub.y += "{rng.choice("xyz")}"',
    lambda: f"{rng.choice(['b1', 'b2', 's1', 's2'])}.x = {rng.randrange(100, 200)}",
    lambda: f"{rng.choice(['b1', 'b2', 's1', 's2'])}.bump()",
    lambda: f'{rng.choice(["b1", "s1", "s2"])}.y = "{rng.choice("klm")}"',
    lambda: f"{rng.choice(['b1', 'b2', 's1', 's2'])}.x += {rng.randrange(1, 9)}",
]

for n in range(count):
    lines = [HEADER, 'show("start")']
    for i in range(rng.randrange(8, 16)):
        lines.append(rng.choice(OPS)())
        lines.append(f'show("{i}")')
    with open(os.path.join(outdir, f"fc{seed}_{n:03d}.py"), "w") as fh:
        fh.write("\n".join(lines) + "\n")
print(count)
