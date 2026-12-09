# pystachy: dynamic-any
# The helper of tests/programs/inference/standin_iterator_type_module.py: a module that opts in
# to dynamic Any, so that the program uses it, while the main module does not
from typing import Any


def box(x: Any) -> Any:
    return x
