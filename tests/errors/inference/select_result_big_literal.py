# error: f() returns both tuple[int,int] and str (each function has one return type) (compiling f(int+) for the call at tests/errors/inference/select_result_big_literal.py:11)
# pystachy: python-int
# A selector's test against an int literal past 64 bits is not decided where the function
# compiles (the compiler's ints have 64 bits), so both returns are compiled.
def f(mode: int):
    if mode == 9223372036854775808:
        return (1, 2)
    return "small"


print(f(1))
print(f(mode=2))
