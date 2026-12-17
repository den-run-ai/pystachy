from typing import Callable, ClassVar


class Registry:
    handlers: ClassVar[dict[str, Callable[[int], int]]] = {}

    @classmethod
    def register(cls, name: str, f: Callable[[int], int]) -> None:
        cls.handlers[name] = f

    def run(self, name: str, v: int) -> int:
        return self.handlers[name](v)


def sq(x: int) -> int:
    return x * x


Registry.register("sq", sq)
Registry.register("neg", lambda x: -x)
Registry.register("abs", abs)
r = Registry()
print([r.run(k, -4) for k in sorted(Registry.handlers)], len(r.handlers))
