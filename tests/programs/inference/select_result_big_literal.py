# pystachy: python-int
# A selector's test against an int literal outside 64 bits is left to run, as the program compares
# it; another selector still chooses the result.
def f(mode: int, wide: bool):
    n = 0
    if mode == 9223372036854775808:
        n += 1
    if mode < -9223372036854775809:
        n += 2
    if mode in (18446744073709551616, 5):
        n += 4
    if mode != -9223372036854775808:
        n += 8
    if wide:
        return (n, mode)
    return str(n)


print(f(1, False))
print(f(5, True))
print(f(mode=9, wide=True))
