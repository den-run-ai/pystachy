# error: 'q' is None here, and a while test that reads it before its := gives it a value is not supported
def count(p=None, q=None) -> None:
    n = 0
    while [(p := n + 1), print(p, q), (q := n)] and n < 2:
        n += 1
    print("end", p, q)


count()
