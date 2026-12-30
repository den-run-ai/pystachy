# error: __iter__ = None in the body of class Seq is not supported: CPython reads None bound to a special method's name as the absence of the operation (write a method that raises TypeError instead)
class Seq:
    __iter__ = None

    def __getitem__(self, i: int) -> int:
        if i > 2:
            raise IndexError(i)
        return i


print(3 in Seq())
