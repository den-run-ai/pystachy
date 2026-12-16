# error: mapping patterns require a dict subject, got dict[str,int] | None
# CPython: map no. An optional dict subject needs narrowing before a mapping pattern
def f(v: dict[str, int] | None) -> str:
    match v:
        case {"a": x}:
            return "map"
    return "no"


print(f({"a": 1}), f(None))
