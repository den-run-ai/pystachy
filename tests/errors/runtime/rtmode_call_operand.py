# error: _rt.call() takes (_rt.Ptr, and up to eight ints), not (_rt.Ptr, str)
import _rt


def pys_call_of(f: _rt.Ptr, s: str) -> int:
    return _rt.call(f, s)
