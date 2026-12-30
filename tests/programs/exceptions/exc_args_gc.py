# e.args kept across collections: the tuple an exception keeps is reached only through it (its
# Exc, or its object's hidden field), and the program allocates in between
class Tagged(Exception):
    def __init__(self, n: int) -> None:
        super().__init__("tag" + str(n), n)


def make(n: int) -> Exception:
    try:
        if n % 3 == 0:
            raise ValueError("v" + str(n), n * 2)
        if n % 3 == 1:
            raise Tagged(n)
        print({n: 1}[n + 1])
    except Exception as e:
        return e
    return RuntimeError()


kept: list[Exception] = [make(n) for n in range(60)]
junk: list[str] = []
for i in range(20000):
    junk.append(str(i) * 3)
    if len(junk) > 50:
        junk = []
total = 0
for e in kept:
    a = e.args
    total += len(a)
    print(type(e).__name__, a)
print(total)
