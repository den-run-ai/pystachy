# pystachy: dynamic-any
# A module that opts in, whose numeric lists and dict the importing program (dynany_identity_scope_lists.py),
# which does not, mutates: each read here into Any finds the item last stored, one object per slot
# (docs/dynamic-any.md#identity-scope).
from typing import Any

xs: list[int] = [int("1000"), int("2000"), int("3000")]
fs: list[float] = [float("1.5"), float("2.5")]
opts: list[int | None] = [int("10"), None]
table: dict[str, int] = {"a": int("7000")}
held: list[Any] = []


def hold() -> None:
    for x in xs:
        held.append(x)


def same(i: int) -> bool:
    a: Any = xs[i]
    b: Any = xs[i]
    return a is b


def show() -> str:
    items: list[Any] = [x for x in xs]
    stable = all(same(i) for i in range(len(xs)))
    a: Any = fs[0]
    b: Any = fs[0]
    o: Any = opts[0]
    t: Any = table["a"]
    return f"{items} {stable} {a} {a is b} {o} {t} {held}"


def made(ys: list[int]) -> str:
    first: Any = ys[0]
    again: Any = ys[0]
    last: Any = ys[-1]
    ys.append(int("9000"))
    return f"{first} {last} {first is again} {ys}"
