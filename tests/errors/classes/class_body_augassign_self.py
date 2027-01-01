# error: a class body may only contain fields, methods, a docstring, pass and ..., not an augmented assignment (x op= v) other than one right after x = w that keeps the type of w, a number, a str or a bytes (x += 1, x *= 2)
# x += x reads the value that the folded statement is still computing: not folded.
class Twice:
    x = "a"
    x += x


print(Twice.x)
