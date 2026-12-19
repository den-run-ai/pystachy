# pystachy: dynamic-any
# An imported library class whose initializer no static call compiles is constructed through
# Any as CPython does (#2252); the argument's effect comes first.
from typing import Any
from string import Template


def argument() -> str:
    print("argument")
    return "$value"


factory: Any = Template
try:
    factory(argument())
    print("constructed")
except NotImplementedError as exc:
    print(str(exc))
