class Index:
    def __init__(self):
        self.by = {}

    def add(self, k: str, w: str):
        if k not in self.by:
            self.by[k] = []
        self.by[k].append(w)


ix = Index()
for i in range(2000):
    ix.add(str(i % 7), "w" + str(i))
print(sorted(ix.by), len(ix.by["3"]), ix.by["3"][-1])
