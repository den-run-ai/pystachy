# error: mapping patterns require a dict subject, got D
# CPython: map. A dict subclass's object is not supported as a mapping pattern's subject
class D(dict[str, int]):
    pass


def f(v: D) -> str:
    match v:
        case {"a": x}:
            return "map"
    return "no"


print(f(D(a=1)))
