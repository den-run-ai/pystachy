# error: copy.copy() of an object of Tags, a class that derives from set, is not supported yet
import copy


class Tags(set[str]):
    pass


t = copy.copy(Tags(["a"]))
print(t)
