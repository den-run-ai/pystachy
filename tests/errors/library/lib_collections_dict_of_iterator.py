# error: dict() of an object ('Stepped') is not supported: make the dict with a comprehension ({k: v for k, v in x.items()})
# keys() an iterator object of the program: CPython calls its __iter__() twice (dict() takes
# iter() of what keys() returns, and list() of that takes it again) and asks it for a length
# (tests/programs/library/lib_collections_dict_of_keys.py has the results that are copied)
class Steps:
    def __init__(self) -> None:
        self.n = 0

    def __iter__(self) -> "Steps":
        print("iter")
        return self

    def __next__(self) -> str:
        self.n += 1
        if self.n > 2:
            raise StopIteration
        return "k" + str(self.n)


class Stepped:
    def keys(self) -> Steps:
        return Steps()

    def __getitem__(self, k: str) -> int:
        return len(k)


print(dict(Stepped()))
