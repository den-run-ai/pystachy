# A field that holds an empty dict so far takes its type from .get(k, v) and .setdefault(k, v),
# as a variable's dict does: the counting idiom self.d[k] = self.d.get(k, 0) + 1.
class WordCounter:
    def __init__(self):
        self.counts = {}

    def add(self, word):
        self.counts[word] = self.counts.get(word, 0) + 1


class FirstSeen:
    def __init__(self):
        self.pos = {}

    def first(self, w, i):
        return self.pos.setdefault(w, i)


wc = WordCounter()
for w in "the cat the dog the".split():
    wc.add(w)
print(wc.counts, max(wc.counts, key=wc.counts.get))
fs = FirstSeen()
print(fs.first("a", 0), fs.first("b", 1), fs.first("a", 2), fs.pos)
