class Loose(set):
    def __eq__(self, o: object) -> bool:
        return True
    def __hash__(self) -> int:
        return 0

a = Loose([1])
print(a == {2}, a != {2}, {2} == a, [a].count({9}))
