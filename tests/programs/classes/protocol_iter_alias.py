# A Protocol imported under another name declares an interface whose table iterates a builtin
# container (alone in its program: another Protocol class could load what this one needs)
from typing import Iterator, Protocol as P


class Nums(P):
    def __iter__(self) -> Iterator[int]: ...


ns: Nums = [1, 2]
print(list(ns))
for x in ns:
    print(x)
