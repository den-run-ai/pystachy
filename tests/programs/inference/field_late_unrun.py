# A field that only a method the program never calls (whose parameter is not typed) assigns:
# reflection reads it as absent, as for an attribute no code assigns.


class P:
    def __init__(self):
        self.a = 1

    def never(self, v):
        self.z = v


p = P()
print(hasattr(p, "z"), getattr(p, "z", "dflt").upper())
print(vars(p), p.__dict__, sorted(dir(p))[-3:])
