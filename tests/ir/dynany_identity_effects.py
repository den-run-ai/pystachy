# pystachy: dynamic-any
# Effect summaries (IFn.fx) in a program with dynamic values: tools/check_ir.sh compiles this with
# PYSTACHY_IRFX=1 and compares the letters with dynany_identity_effects.fx. A function that
# returns a number stores its result's identity box through the slot its caller passes
# (%idret): wB, not the raw writes of lists, dicts and objects (number, twice); its callers carry
# the letter (caller), beside what else they write (appended).
def number(x: int) -> int:
    return x + 1


def twice(x: float) -> float:
    return x * 2


def caller(n: int) -> int:
    return number(n) * 2


def appended(xs: list[int]) -> int:
    xs.append(number(1))
    return len(xs)


def nothing() -> None:
    pass


print(caller(3), appended([1]), twice(1.5))
nothing()
