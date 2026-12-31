# str.format() of a run-time format string raises CPython's TypeError for a keyword given twice as
# the group that repeats it merges: a ** group once it is evaluated, or the run of keywords after
# one once all of them are, so that a later group never runs (and its error does not replace it).
from collections.abc import Iterator


def text(s: str) -> str:
    return s + ""


def note(s: str) -> int:
    print("eval", s)
    return 1


def boom() -> int:
    raise ValueError("later group ran")


def counted(n: int) -> Iterator[int]:
    for i in range(n):
        print("yield", i)
        yield i


def attempt(label: str, f) -> None:
    try:
        print(label, f())
    except (TypeError, ValueError) as e:
        print(label, type(e).__name__ + ":", e)


def forward(fmt: str, **kw: int) -> str:
    return fmt.format(x=1, **kw, y=note("y after kwargs"))


fmt = text("{a} {b}")
attempt("display", lambda: fmt.format(a=1, **{"a": 2}, b=note("b after display")))
attempt("raising", lambda: fmt.format(a=1, **{"a": 2}, b=boom()))
attempt("run", lambda: fmt.format(**{"a": 1}, a=note("a in run"), b=note("b in run")))
attempt("two groups", lambda: fmt.format(**{"a": 1}, **{"a": 2, "b": note("b in second")}, c=note("c after")))
attempt("sole star", lambda: text("{}").format(*counted(2), a=1, **{"a": 2}))
attempt("kwargs", lambda: forward(text("{x}"), x=2))
attempt("fine", lambda: fmt.format(a=1, **{"b": 2}))
