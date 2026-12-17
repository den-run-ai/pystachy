from typing import Callable, ClassVar


class Fmt:
    conv: ClassVar[Callable[[int], str]] = str
    pick: ClassVar[Callable[[int], int]] = abs

    def show(self, v: int) -> str:
        return self.conv(self.pick(v))


class Hex(Fmt):
    conv: ClassVar[Callable[[int], str]] = hex


for f in [Fmt(), Hex()]:
    print(f.show(-255), type(f).conv(10), f.pick(-1))
