# error: a mapping pattern key of type bool requires a dict subject with bool keys (or keys of a type its values never equal), got dict[int,str]
# CPython: map one (True equals the key 1). A key that is a number of another type than the dict's
# keys is not supported
def f(v: dict[int, str]) -> str:
    match v:
        case {True: x}:
            return "map " + x
    return "no"


print(f({1: "one"}))
