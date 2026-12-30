# A reader compiled before the store that types the field (get() before see(), whose store is
# under a test of the field for None): its provisional read is compiled again, on the pass that
# declares the field int | None from the start, so get() returns 7, not None (#2283).
class Once:
    def __init__(self):
        self.first = None

    def see(self, v):
        if self.first is None:
            self.first = v

    def get(self):
        return self.first


o = Once()
print(o.get())
o.see(7)
o.see(9)
print(o.get())
