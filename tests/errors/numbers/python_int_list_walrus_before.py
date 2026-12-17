# error: python_int_list_walrus_before.py:6: error: local variable 't' is read before its first assignment; declare it first (t: T)
# pystachy: python-int
# An argument of a list[int]'s append() that reads a name before the := that binds it (CPython
# raises UnboundLocalError), in a module whose ints promote (#1381)
def g(s: str, out: list[int]) -> None:
    out.append(len(t) + len((t := s)))


g("ab", [])
