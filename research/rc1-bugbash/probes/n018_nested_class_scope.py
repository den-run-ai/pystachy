class Outer:
    v = 1
    class Inner:
        try:
            w = v
        except NameError:
            w = -1

print(Outer.Inner.w)
