# a comprehension's variable with the name of a local: what the comprehension learns of its own
# variable says nothing of the local after it
def twice(x: str | None, pairs: list[tuple[str | None, str]]) -> None:
    ys = [len(x) for x, x in pairs]
    try:
        print(ys, len(x))
    except TypeError as e:
        print(ys, "TypeError:", e)


def later(x: str | None, opts: list[str | None]) -> None:
    ys = [len(x) for x in opts for y in [0, 1] for x in ["abc"] * len([x])]
    try:
        print(ys, len(x))
    except TypeError as e:
        print(ys, "TypeError:", e)


def keyed(x: str | None, pairs: list[tuple[str | None, str]]) -> None:
    ys = {len(x): x for x, x in pairs}
    zs = {len(x) for x, x in pairs}
    try:
        print(ys, zs, len(x))
    except TypeError as e:
        print(ys, zs, "TypeError:", e)


twice(None, [(None, "ab")])
twice("hello", [(None, "ab")])
later(None, ["q", None])
later("hello", ["q", None])
keyed(None, [(None, "ab")])
keyed("hello", [(None, "ab")])
