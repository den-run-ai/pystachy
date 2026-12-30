# A local given None and then an empty container that a fill after it types: T | None, as if
# annotated so, narrowed by the test that guards the empty container's store.
def run(n):
    acc = None
    for i in range(n):
        if acc is None:
            acc = []
        acc.append(i)
    return acc


def index(words):
    seen = None
    for w in words:
        if seen is None:
            seen = {}
        seen[w] = len(w)
    return seen


def doubled(xs):
    out = None
    for x in xs:
        if out is None:
            out = list()
        out.append(x * 2.5)
    return out


def tags(words):
    found = None
    for w in words:
        if found is None:
            found = set()
        found.add(w[0])
    return found


print(run(3), run(0), index(["a", "bb"]), index(["c"]), doubled([1, 2]), sorted(tags(["ab", "ac", "b"])))
