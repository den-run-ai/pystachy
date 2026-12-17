# __divmod__, __rdivmod__ and __rpow__ may be templates, as __add__, __radd__ and __pow__ may:
# each call types the unannotated parameter, and the result's type follows it.
class Meters:
    def __init__(self, n: int) -> None:
        self.n = n

    def __divmod__(self, other):
        if isinstance(other, Meters):
            return divmod(self.n, other.n)
        return (Meters(self.n // other), Meters(self.n % other))

    def __rdivmod__(self, other):
        return divmod(other, self.n)

    def __rpow__(self, other):
        return other ** self.n

    def __repr__(self) -> str:
        return f"Meters({self.n})"


m = Meters(17)
print(divmod(m, Meters(5)), divmod(m, 5), divmod(m, Meters(5))[0] + 1)
print(divmod(40, m), divmod(40.5, m), divmod(True, m))
print(2 ** m, 2.0 ** Meters(-2), (3 ** Meters(2)) + 1)
