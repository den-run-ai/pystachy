# error: a class body may only contain fields, methods, a docstring, pass and ..., not an assignment to anything but one name (x = v)
# a = b = [] binds both names to one list, which two assignments would not: not split.
class Shared:
    a = b = []


Shared.a.append(1)
print(Shared.b)
