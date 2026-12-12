# Build the tuple before checking its entries. A later read may raise even when
# the first entry matches. A later None raises only when the test reaches it.
class A:
    pass


class B(A):
    pass


def check(x: A, k: type[A] | None) -> bool:
    return isinstance(x, (B, k))


def before(x: A, k: type[A] | None) -> bool:
    return isinstance(x, (k, Later))


def item(i: int) -> type[A]:
    print("item", i)
    return B


def order(x: A, k: type[A]) -> bool:
    return isinstance(x, (item(1), k, item(2)))


print(order(B(), A))
print(check(B(), None), check(A(), A), check(A(), B))
try:
    print(check(A(), None))
except TypeError:
    print("bad class")

for kind in [A, None]:
    try:
        print(before(A(), kind))
    except NameError:
        print("unbound")


class Later(A):
    pass


print(before(Later(), B), before(A(), B))
