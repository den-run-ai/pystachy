# error: cannot infer the type of class attribute 'm'; annotate it (m: T = ...)
# A name the body binds twice is not read through the class: which value it holds depends on
# where the read is.
class Twice:
    n = [1]
    m = n
    n = [2]


print(Twice.m)
