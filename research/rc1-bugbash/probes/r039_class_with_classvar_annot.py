from typing import ClassVar

class Conf:
    defaults: ClassVar[dict[str, int]] = {"a": 1}
    def __init__(self) -> None:
        self.vals = dict(Conf.defaults)

c = Conf()
c.vals["b"] = 2
print(c.vals, Conf.defaults)
