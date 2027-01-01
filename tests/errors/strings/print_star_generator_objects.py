# error: unpacking a Generator[A] into the arguments of print() is not supported: str() of its A items may run the program's code, which print() runs between its writes
# print() writes each item's str as it makes it, so a __str__ that prints interleaves with what
# print writes (CPython prints "str 1", then "A1 str 2", then "A2"); Pystachy joins the strs first.
class A:
    def __init__(self, n: int) -> None:
        self.n = n

    def __str__(self) -> str:
        print("str", self.n)
        return f"A{self.n}"


print(*(A(i) for i in range(1, 3)))
