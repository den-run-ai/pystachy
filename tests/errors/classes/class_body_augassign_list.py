# error: a class body may only contain fields, methods, a docstring, pass and ..., not an augassign statement
# += of a list extends it in place, which another name bound to it sees: not folded.
class Names:
    names = ["a"]
    names += ["b"]


print(Names.names)
