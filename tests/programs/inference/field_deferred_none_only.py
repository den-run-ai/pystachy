# A field whose __init__ value shows no type (a call of an unannotated function) and only ever
# holds None: its first compiled store types it None, and a read then finds that store's value
# was __init__'s None, as for self.v = None (#118)


def pick(k):
    return k


class B:
    def __init__(self) -> None:
        self.v = pick(k=None)


class S(B):
    pass


b = B()
print(b.v, b.v is None)
print(S().v)
