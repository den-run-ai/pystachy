# Deliberately no dynamic-any directive: this module stores numbers into storelib's variable and
# field, which opts in and reads them as Any values. Each store leaves storelib's companion box
# null or exact, so no read finds an older number (docs/dynamic-any.md#identity-scope).
import storelib

c = storelib.Cell(int("2000"))
storelib.hold_g()
storelib.hold_n(c)
print(storelib.show(c))
storelib.g = int("3000")
c.n = int("4000")
print(storelib.show(c))
storelib.g += 1
c.n += 1
storelib.hold_g()
storelib.hold_n(c)
print(storelib.show(c))


def bump(x: storelib.Cell, k: int) -> None:
    x.n = k
    storelib.g = k + 1


bump(c, int("5000"))
print(storelib.show(c))
