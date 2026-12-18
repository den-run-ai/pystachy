# error: 'p' is None here, and a while test that reads it before its := gives it a value is not supported
def count(p=None) -> None:
    n = 0
    while [print(p), (p := n + 1)] and n < 2:
        n += 1
    print("end", p)


count()
