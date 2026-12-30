# As none_field_reader_recompiled, with the store under 'is None or v > self.best' (#2283).
class Best:
    def __init__(self):
        self.best = None

    def see(self, v):
        if self.best is None or v > self.best:
            self.best = v

    def get(self):
        return self.best


m = Best()
print(m.get())
for v in [1, 3, 2]:
    m.see(v)
print(m.get())
