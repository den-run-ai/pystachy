# A generator that a class's __iter__ returns, rather than one its __iter__ makes by yielding,
# is not closed where a loop over the object stops early, as a generator the program drops is
# not (tests/deviations/gen_finalization.py): the loop does not own it, which the object may
# hold. CPython closes a new one as the loop's reference goes, here at the break ("release"
# before "after the break"); one the object holds stays open there in both.
from collections.abc import Iterator


class Fresh:
    def __iter__(self) -> Iterator[int]:
        return self.items()

    def items(self) -> Iterator[int]:
        print("acquire")
        try:
            yield 1
            yield 2
        finally:
            print("release")


for x in Fresh():
    print("got", x)
    break
print("after the break")
for x in Fresh():
    print("got", x)
print("after the end")
