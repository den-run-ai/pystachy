# error: expected int, got None
def count(p=None) -> None:
    n = 0
    while [(p := None) if n > 5 else 0, print(p), (p := n + 1)] and n < 2:
        n += 1
    print("end", p)


count()
