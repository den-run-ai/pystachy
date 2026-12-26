# A generator that yields a str | None item once it has given it a default in its loop: the
# typed-IR check must prove the yielded value a str (see optional/none_loop_default.py).
def defaulted(ps: list[str | None]):
    for x in ps:
        if x is None:
            x = "dflt"
        yield x


def pairs(ps: list[tuple[int, str] | None]):
    for x in ps:
        if x is None:
            x = (7, "d")
        yield x


for s in defaulted(["b", None, "cherry"]):
    print((s, len(s)))
for p in pairs([None, (1, "a")]):
    print(p[0] + 1, p[1])
