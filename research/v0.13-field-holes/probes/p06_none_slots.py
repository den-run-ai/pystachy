class T:
    def __init__(self):
        self.slots = [None] * 3

    def put(self, i: int, s: str):
        self.slots[i] = s


t = T()
t.put(1, "x")
print(t.slots)
