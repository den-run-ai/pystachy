# error: isinstance() is only supported with the builtin types and classes as its second argument
# The first item holds an int. A later class object cannot make the tuple valid.
class A:
    pass


class B(A):
    pass


def check_tuple(x: A, A: int, k: type[A]) -> bool:
    return isinstance(x, (A, k))


print(check_tuple(B(), 1, B))
