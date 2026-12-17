# A program's own module named heapq, found before lib/'s (the case's .path): its functions are
# Python functions, which bind to an object they are read through, unlike lib/heapq.py's stand-ins
# for CPython's builtins (specs.NOBIND).
def heappush(obj: object, x: int = 100) -> int:
    return x
