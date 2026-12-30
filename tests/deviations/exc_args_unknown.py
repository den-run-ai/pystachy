# The args of a KeyError whose key no object value made by the run time holds (an object of the
# program's classes, a str where a table of the program holds bytes keys, which the run time cannot
# tell from strs), of decimal's signals, whose CPython args hold a list of signal classes, and of
# an exception lib's code makes of an argument that cannot be an object value (subprocess's
# CalledProcessError of its command list) raise NotImplementedError where they are read; CPython
# gives (Point(2),), ('nope',), ([<class 'decimal.DivisionByZero'>],) and (3, ['sh', '-c',
# 'exit 3']). str(e) is CPython's.
import decimal
import subprocess


class Point:
    def __init__(self, x: int) -> None:
        self.x = x

    def __repr__(self) -> str:
        return f"Point({self.x})"

    def __hash__(self) -> int:
        return self.x

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Point) and other.x == self.x


where = {Point(1): "a"}
raw = {b"k": 1}
names = {"a": 1}
print(raw[b"k"])


def attempt(k: int) -> None:
    try:
        if k == 0:
            print(where[Point(2)])
        elif k == 1:
            print(names["nope"])
        elif k == 2:
            print(decimal.Decimal(1) / decimal.Decimal(0))
        else:
            subprocess.run(["sh", "-c", "exit 3"], check=True)
    except (KeyError, ArithmeticError, subprocess.SubprocessError) as e:
        print(type(e).__name__, str(e))
        try:
            print(e.args)
        except NotImplementedError as missing:
            print("NotImplementedError:", missing)


for k in range(4):
    attempt(k)
