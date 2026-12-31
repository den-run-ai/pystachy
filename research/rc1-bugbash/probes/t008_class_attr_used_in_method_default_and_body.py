class Cfg:
    limit = 3
    def clip(self, xs: list[int]) -> list[int]:
        return xs[:self.limit]

c = Cfg()
print(c.clip([1, 2, 3, 4, 5]))
Cfg.limit = 1
print(c.clip([1, 2, 3]))
c.limit = 4
print(c.clip([1, 2, 3, 4, 5]), Cfg.limit)
