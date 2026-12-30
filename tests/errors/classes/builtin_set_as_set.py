# error: expected set[int], got Ids: an object of a class that derives from set is not stored or passed as a set yet
class Ids(set[int]):
    pass


xs: list[set[int]] = [Ids([1])]
print(xs)
