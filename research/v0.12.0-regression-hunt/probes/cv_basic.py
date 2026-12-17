from typing import Callable, ClassVar
def double(x: int) -> int:
    return x * 2
class K:
    op: ClassVar[Callable[[int], int]] = double
    def run(self, v: int) -> int:
        return K.op(v)
print(K.op(3), K().run(4))
K.op = lambda x: x + 100
print(K.op(3), K().run(4))
