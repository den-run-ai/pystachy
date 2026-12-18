# error: unsupported call len(A | B)
class A:
    def __len__(self) -> int:
        return 1


class B:
    def __len__(self) -> int:
        return 2


def size(v: A | B) -> int:
    # (a truth test selects each class's own; len() needs the member)
    if v:
        return len(v)
    return 0


print(size(A()), size(B()))
