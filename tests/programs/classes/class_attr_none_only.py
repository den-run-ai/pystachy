# A class attribute bound to None without an annotation that no code gives another value holds
# None: read through the class, an object and a subclass, stored None again, and reflected.
class T:
    maxDiff = None
    other = None

    def reset(self) -> None:
        self.maxDiff = None


class U(T):
    pass


t = T()
t.reset()
T.other = None
print(T.maxDiff, t.maxDiff, U().maxDiff, U.other, t.other is None)
print(getattr(t, "maxDiff"), hasattr(t, "maxDiff"))
print(t.maxDiff == None, repr(U.maxDiff), str(T.other))
