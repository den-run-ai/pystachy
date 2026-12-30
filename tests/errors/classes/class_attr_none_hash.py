# error: __hash__ = None in the body of class Key is not supported: CPython reads None bound to a special method's name as the absence of the operation (a class that defines __eq__ without __hash__ is unhashable already: remove the statement)
class Key:
    def __eq__(self, other: object) -> bool:
        return True

    __hash__ = None


print(Key() == Key())
