# error: a mapping pattern key of type str requires a dict subject with str keys (or keys of a type its values never equal), got dict[Any,int]
# CPython: map. A dict whose keys are object values is not supported as a mapping pattern's subject
def f(v: dict[object, int]) -> str:
    match v:
        case {"a": x}:
            return "map"
    return "no"


print(f({"a": 1}))
