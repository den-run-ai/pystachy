# error: a class body may only contain fields, methods, a docstring, pass and ..., not an augmented assignment (x op= v) other than one right after x = w that keeps the type of w, a number, a str or a bytes (x += 1, x *= 2)
# += of a list extends it in place, which another name bound to it sees: not folded.
class Names:
    names = ["a"]
    names += ["b"]


print(Names.names)
