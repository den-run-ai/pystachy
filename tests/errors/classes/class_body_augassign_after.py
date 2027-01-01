# error: a class body may only contain fields, methods, a docstring, pass and ..., not an augmented assignment (x op= v) other than one right after x = w that keeps the type of w, a number, a str or a bytes (x += 1, x *= 2)
# x += v after another statement, which may read x in between: not folded.
class Count:
    n = 1
    m = 2
    n += 1


print(Count.n)
