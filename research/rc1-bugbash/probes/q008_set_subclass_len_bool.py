class Fake(set):
    def __len__(self) -> int:
        return 0

f = Fake([1, 2])
print(len(f), bool(f), sorted(f))
