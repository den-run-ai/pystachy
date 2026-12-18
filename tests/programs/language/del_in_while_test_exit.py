# A while test's read of a local that the loop's body deleted ends the program as any
# UnboundLocalError does (#2248)
def f() -> None:
    x = 1
    n = 0
    while (print("was", x), n < 3)[1]:
        del x
        n += 1


f()
