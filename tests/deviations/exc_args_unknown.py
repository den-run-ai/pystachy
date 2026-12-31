# The args of a KeyError whose key no object value holds (an object of the program's classes, also
# in a tuple; a bytes), of decimal's signals, whose CPython args hold a list of signal classes, and
# of an exception lib's code makes of an argument that cannot be an object value (subprocess's
# CalledProcessError of its command list) raise NotImplementedError where they are read; CPython
# gives (Point(2),), (b'nope',), ([<class 'decimal.DivisionByZero'>],), (3, ['sh', '-c',
# 'exit 3']) and (('t', Point(3)),). str(e) and the calls of a key's __hash__ (once for a miss,
# once for a hit) are CPython's.
import decimal
import subprocess


HASHES = [0]


class Point:
    def __init__(self, x: int) -> None:
        self.x = x

    def __repr__(self) -> str:
        return f"Point({self.x})"

    def __hash__(self) -> int:
        HASHES[0] += 1
        return self.x

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Point) and other.x == self.x


where = {Point(1): "a"}
tagged = {("t", Point(1)): 1}
raw = {b"k": 1}
names = {b"a": 1}
print(raw[b"k"])


def attempt(k: int) -> None:
    try:
        if k == 0:
            print(where[Point(2)])
        elif k == 1:
            print(names[b"nope"])
        elif k == 2:
            print(decimal.Decimal(1) / decimal.Decimal(0))
        elif k == 3:
            subprocess.run(["sh", "-c", "exit 3"], check=True)
        else:
            print(tagged[("t", Point(3))])
    except (KeyError, ArithmeticError, subprocess.SubprocessError) as e:
        print(type(e).__name__, str(e))
        try:
            print(e.args)
        except NotImplementedError as missing:
            print("NotImplementedError:", missing)


for k in range(5):
    HASHES[0] = 0
    attempt(k)
    print("hashes", HASHES[0])
HASHES[0] = 0
print(tagged[("t", Point(1))], "hashes", HASHES[0])
