# error: a class body may only contain fields, methods, a docstring, pass and ..., not an augassign statement
# x += v after another statement, which may read x in between: not folded.
class Count:
    n = 1
    m = 2
    n += 1


print(Count.n)
