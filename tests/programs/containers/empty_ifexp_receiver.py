# Empty lists filled through a conditional expression that gives one or the other: each takes
# the type of the item appended, whichever it is given
evens = []
odds = []
for i in range(5):
    (evens if i % 2 == 0 else odds).append(i)
print(evens, odds)


def split(words):
    short = []
    long = []
    for w in words:
        (short if len(w) < 4 else long).append(w)
    return short, long


print(split(["a", "abcd", "xy", "hello"]))
seen = set()
other = set()
for c in "abcab":
    (seen if c < "b" else other).add(c)
print(sorted(seen), sorted(other))
