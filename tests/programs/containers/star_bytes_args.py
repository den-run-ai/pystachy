# f(*b) and print(*b) of a bytes: its ints are the arguments, taken where the star stands, beside
# other arguments, a sole star with keywords too
def show(*xs: object) -> str:
    return " ".join(str(x) for x in xs) + f" ({len(xs)})"


def two(a: int, b: int) -> int:
    return a * 1000 + b


def note(s: str) -> int:
    print("eval", s)
    return 0


data = b"ab"
print(*data)
print(*data, sep="-")
print(*b"", "|")
print(two(*data), show(*data), show(0, *data, 9))
print(max(*b"xyz"), min(*data))
print(note("before"), *data, note("after"))
print(show(*data, *b"c"), [*data])
