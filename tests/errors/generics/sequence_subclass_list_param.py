# error: sequence_subclass_list_param.py:17: error: expected list[B], got list[D]
# CPython prints 2: a list[B] parameter may add a B, which the caller's list of D's cannot hold
class B:
    pass


class D(B):
    pass


def grow(xs: list[B]) -> int:
    xs.append(B())
    return len(xs)


ds: list[D] = [D()]
print(grow(ds))
