# error: expected int, got str
def count(p=None) -> None:
    n = 0
    while [print(p), (p := (str(p) + "!" if p is not None else 0))] and n < 3:
        n += 1
    print("end", p)


count()
