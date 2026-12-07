# pystachy: identity-inert
"""An identity-inert module that passes its numbers to a tracking module of promoting ints."""
import inert_promoting


def run(text: str) -> str:
    n = int(text)
    kept = inert_promoting.widen(n, False)
    out = [str(kept), str(inert_promoting.widen(n, True)), str(kept is kept), str(inert_promoting.WIDE)]
    out.append(str(inert_promoting.keep(n, 1)))
    out.append(str(inert_promoting.keep(n, 10**6)))
    return " ".join(out)
