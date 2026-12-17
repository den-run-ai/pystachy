from typing import Callable, ClassVar


def neg(x: int) -> int:
    return -x


class Button:
    def __init__(self, cb: Callable[[int], int]) -> None:
        self.cb = cb
        self.clicks = 0

    def click(self, v: int) -> int:
        self.clicks += 1
        return self.cb(v)


class Toggle(Button):
    def click(self, v: int) -> int:
        return super().click(v) * 10


bs = [Button(neg), Button(abs), Toggle(lambda x: x + 1), Button(Toggle(neg).click)]
print([b.click(-3) for b in bs], [b.clicks for b in bs])
bs[0].cb = abs
print(bs[0].click(-9), bs[0].cb(-2))
