class Always(set):
    def __contains__(self, x: object) -> bool:
        return True

a = Always([1])
print(5 in a, 1 in a, len(a), sorted(a), {5} <= a)
