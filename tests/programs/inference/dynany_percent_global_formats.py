# pystachy: dynamic-any
# A module's single-binding str formats stay constant formats where a % of an Any value adds lib's
# _pystachy_percent to the program, whose functions bind locals of the same names (fmt, key):
# fmt % vars(x), fmt % x.__dict__ and key.format_map(vars(x)), and % of the Any value itself
from typing import Any


class Flat:
    def __init__(self, name: str, value: int) -> None:
        self.name = name
        self.value = value


fmt = "%(name)s %(value)d"
key = "{name}={value:>4} {name!r}"
r = Flat("c", 2)
print(fmt % r.__dict__)
print(fmt % vars(r))
print(key.format_map(vars(r)))
anything: Any = 7
print("%d|%5.2f|%r" % (anything, anything, anything))
