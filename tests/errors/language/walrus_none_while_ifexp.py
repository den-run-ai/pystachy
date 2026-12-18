# error: 'p' is None here, and a while test that reads it before its := gives it a value is not supported
def count(p=None) -> None:
    n = 0
    while (n < 2) if [print(p), (p := n + 1)] else False:
        n += 1
    print("end", p)


count()
