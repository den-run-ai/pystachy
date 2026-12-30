# pystachy: python-int
# In a module whose ints promote, an augmented assignment of an int class attribute right after its
# binding gives the promoting int that CPython computes, also past 64 bits.
class Big:
    n = 2 ** 62
    n *= 4
    n += 1
    small = 10
    small -= 3


print(Big.n, Big().n - 1, Big.small, Big.small * 2 ** 70)
