from dataclasses import dataclass

def mk(x: int):
    @dataclass
    class P:
        x: int
    return P(x)

a = mk(1)
b = mk(1)
print(a, a == b, type(a) is type(b))
