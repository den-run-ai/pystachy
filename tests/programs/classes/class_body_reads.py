# A class-body value, a method's default and a comprehension's first iterable read a name that
# the body binds once before them to a value that is no constant, as CPython reads the class
# namespace: the class attribute's value, the same object for a list.
def made(tag: str) -> list[str]:
    print("made", tag)
    return [tag]


class Cases:
    ROUNDTRIP = ("Hi.", "This is a test.", "")
    CASES = ROUNDTRIP + ("Hi.\r\n", "\r\n")
    N = 3
    M = N * 2
    L = [N, M]
    TAGS = made("a")
    SAME = TAGS
    LENS = [len(c) for c in CASES]

    def pick(self, k: int = M) -> list[int]:
        return self.L + [k]


print(Cases.CASES, Cases.M, Cases.L, Cases.SAME is Cases.TAGS, Cases.LENS)
print(Cases().pick(), Cases().pick(1))
Cases.TAGS.append("b")
print(Cases.SAME, Cases().SAME)
