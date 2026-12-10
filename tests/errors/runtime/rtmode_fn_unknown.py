# error: _rt.fn() takes the name of a function that runtime.py defines and exports (pys_*), as a str literal
import _rt


def helper(p: _rt.Ptr) -> None:
    pass


def pys_address_of() -> _rt.Ptr:
    return _rt.fn("helper")
