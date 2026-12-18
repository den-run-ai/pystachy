# error: 'p' is None here, and a while test that reads it before its := gives it a value is not supported
def count(p=None) -> None:
    n = 0
    while [True and print(p), print(p) if not False else 0, (p := n + 1)] and n < 2:
        n += 1
    print("end", p)


count()
