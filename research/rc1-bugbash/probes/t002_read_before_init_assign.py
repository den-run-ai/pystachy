class C:
    def __init__(self, early: bool) -> None:
        if early:
            print(self.describe())
        self.v = 3
    def describe(self) -> str:
        try:
            return str(self.v)
        except AttributeError:
            return "no v yet"

C(True)
print(C(False).describe())
