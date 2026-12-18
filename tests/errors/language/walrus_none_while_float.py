# error: 'p' is None here, and a while test that reads it before its := gives it a value is not supported
def count(p=None) -> None:
    # 5e-324 is the smallest float above 0.0, so the read runs
    n = 0
    while [print(p) if 5e-324 else 0, (p := n + 1)] and n < 2:
        n += 1
    print("end", p)


count()
