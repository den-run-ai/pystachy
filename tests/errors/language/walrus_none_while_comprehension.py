# error: expected int, got None
def count(p=None) -> None:
    n = 0
    while ([(p := None) for i in range(1) if print(p) is None], (p := n + 1)) and n < 2:
        n += 1
    print("end", p)


count()
