# A generator's calls of a function that stores its *args in a list (#1783): each stored tuple is
# the one its call made, not one the generator's frame shares among them (gen_varargs_returned).
from typing import Iterator

held: list[tuple[int, int]] = []


def keep(*args: int) -> None:
    held.append(args)


def run(n: int) -> Iterator[int]:
    for i in range(n):
        keep(i, i + 10)
        yield i


print(list(run(3)), held)
