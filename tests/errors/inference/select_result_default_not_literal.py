# error: outer.<locals>.choose() returns both tuple[int,int] and str (each function has one return type): its parameter 'flag' chooses which, and this call gives it no literal: pass a literal or annotate the result (compiling outer.<locals>.choose(int) for the call at tests/errors/inference/select_result_default_not_literal.py:18)
# A selector's default chooses only where it is a literal: len here is outer's parameter where the
# def runs, not the builtin where choose is called, so the default is left to run and one return
# type cannot hold both returns.
def zero(s: str) -> int:
    return 0


def outer(len):
    def choose(flag=len("a")):
        if flag:
            return (1, 2)
        return "zero"
    return choose


f = outer(zero)
print(f())
