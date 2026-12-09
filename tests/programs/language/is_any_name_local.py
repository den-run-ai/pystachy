# a local function named __pys_is_any (the name lib's mappingproxy uses for its test of an Any
# value) is that function: a call of it runs it, as in CPython
def probe(x: int) -> str:
    def __pys_is_any(v: int) -> bool:
        print("local ran with", v)
        return v > 0

    if __pys_is_any(x):
        return "positive"
    return "not positive"


print(probe(3))
print(probe(-1))
