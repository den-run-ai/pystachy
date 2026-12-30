# Constructions of an exception class without annotations only in a function template, a
# closure, a lambda and a comprehension: what each passes types the parameter
class Bad(Exception):
    def __init__(self, what):
        super().__init__(f"bad {what}")
        self.what = what


def check(x):
    if x < 0:
        raise Bad(x)
    return x


try:
    print(check(3))
    check(-2)
except Bad as e:
    print(e, e.what * 10)


def outer(n: int):
    def inner() -> None:
        raise Bad(n)
    return inner


try:
    outer(6)()
except Bad as e:
    print(e.what)
errs = [Bad(i) for i in range(3)]
mk = lambda k: Bad(k + 100)
print([e.what for e in errs], mk(9).what, str(mk(1)))
