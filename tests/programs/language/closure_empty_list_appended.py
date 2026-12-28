# A local that starts as an empty list, which append() gives its item type, and that a nested
# function or a lambda then reads: its cell's loads have the list's type, as a slot's do, so
# the IR check accepts the function (PYSTACHY_IRCHECK=1 made it an error).
def nested() -> list[int]:
    k = []
    k.append(1)

    def size() -> int:
        return len(k)

    k.append(2)
    return [size(), k[0]]


def in_lambda() -> list[str]:
    names = []
    names.append("a")
    first = lambda: names[0] + str(len(names))
    names.append("b")
    return [first()] + names


def filled_in_loop(n: int) -> int:
    seen = []
    for i in range(n):
        seen.append(i * i)

    def total() -> int:
        t = 0
        for v in seen:
            t += v
        return t

    return total()


def appended_by_closure() -> list[int]:
    out = []
    out.append(0)

    def push(v: int) -> None:
        out.append(v)

    push(1)
    push(2)
    return out


print(nested(), in_lambda(), filled_in_loop(4), appended_by_closure())
