# isinstance(x, A) where a parameter A shadows class A tests the class the parameter holds, as
# isinstance(x, cls) does: the global class A decided it before (#2045)
class A:
    pass


class B(A):
    pass


def check(x: A, A: type[A]) -> bool:
    return isinstance(x, A)


def check_object(x: object, A: type[A]) -> bool:
    return isinstance(x, A)


print(check(A(), A), check(A(), B), check(B(), B))
print(check_object(A(), B), check_object(B(), B), check_object(1, A))
