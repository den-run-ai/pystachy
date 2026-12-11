# error: isinstance() is only supported with the builtin types and classes as its second argument
# a tuple that holds a parameter shadowing class A holds a class value, as (cls, B) does, which
# isinstance() does not take: the global class A decided it before (#2045)
class A:
    pass


class B(A):
    pass


def check_tuple(x: A, A: type[A]) -> bool:
    return isinstance(x, (A, B))


print(check_tuple(A(), B), check_tuple(B(), A))
