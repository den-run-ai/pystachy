# A in the tuple is the parameter, which can hold a subclass of the global A.
class A:
    pass


class B(A):
    pass


def check_subclass(x: B, A: type[A]) -> bool:
    return isinstance(x, (A, B))


def check_base(x: A, A: type[A]) -> bool:
    return isinstance(x, (A, B))


def check_builtin(x: A, A: type[A]) -> bool:
    return isinstance(x, (A, object))


print(check_subclass(B(), A), check_subclass(B(), B))
print(check_base(A(), B), check_base(B(), A))
print(check_builtin(A(), B), check_builtin(B(), A))
