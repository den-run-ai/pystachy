# A generator's while test reads a local that the loop's body deleted after a yield:
# UnboundLocalError when the generator is resumed (#2248)
from typing import Iterator


def count() -> Iterator[int]:
    x = 1
    n = 0
    while x + n < 5:
        yield n
        del x
        n += 1


try:
    for v in count():
        print("got", v)
except UnboundLocalError as e:
    print("caught", e)
