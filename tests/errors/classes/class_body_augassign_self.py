# error: a class body may only contain fields, methods, a docstring, pass and ..., not an augassign statement
# x += x reads the value that the folded statement is still computing: not folded.
class Twice:
    x = "a"
    x += x


print(Twice.x)
