# error: pick() returns both Tags and set[int] (each function has one return type)
# A function that returns its specialized set[T] parameter on one path and a plain set on
# another has no one return type: there is no union of a set subclass and a set
class Tags(set[int]):
    pass


def pick(s: set[int], b: bool) -> set[int]:
    if b:
        return s
    return {1}


t = Tags([5])
print(pick(t, True) is t, sorted(pick(t, False)))
