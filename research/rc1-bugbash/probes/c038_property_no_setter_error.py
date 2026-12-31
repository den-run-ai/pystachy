class R:
    @property
    def x(self) -> int:
        return 1

r = R()
try:
    r.x = 5
except AttributeError:
    print("readonly")
print(r.x)
