# error: 'p' is None here, and a while test that reads it before its := gives it a value is not supported
def count(p=None) -> None:
    n = 0
    while (p is None or p < 3) and (p := n + 1):
        n += 1
    print("end", p, n)


count()
