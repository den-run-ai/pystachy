# pystachy: identity-inert
"""A module with the old identity-inert marker that passes its numbers to a tracking module."""
import inert_tracked


def run(text: str) -> str:
    n: int | None = int(text) if text.isdigit() else None
    u: int | str = int(text) if text.isdigit() else text
    f = float(len(text)) / 3.0
    out = [str(inert_tracked.widen(n, False)), str(inert_tracked.widen(n, True)), str(inert_tracked.widen(u, False)),
           str(inert_tracked.widen(f, False)), str(inert_tracked.widen(len(text), False)), str(inert_tracked.keep(n))]
    inert_tracked.LEVEL = len(text) + 1000
    inert_tracked.LAST = n
    out.append(str(inert_tracked.LEVEL) + str(inert_tracked.last()))
    return " ".join(out)
