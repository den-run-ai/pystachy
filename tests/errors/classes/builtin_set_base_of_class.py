# error: inheritance from Ids, which derives from set, is not supported
class Ids(set[int]):
    pass


class More(Ids):
    pass


print(len(More()))
