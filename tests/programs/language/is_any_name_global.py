# a module's function named __pys_is_any (the name lib's mappingproxy uses for its test of an Any
# value) is that function, at module level and in other functions: a call of it runs it, as in
# CPython
def __pys_is_any(v: int) -> bool:
    print("global ran with", v)
    return v % 2 == 0


if __pys_is_any(3):
    print("even")
else:
    print("odd")


def probe(x: int) -> str:
    return "even" if __pys_is_any(x) else "odd"


print(probe(4))
