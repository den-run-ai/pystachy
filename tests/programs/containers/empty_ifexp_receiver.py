# Empty lists filled through a conditional expression that gives one or the other (or one of
# three, nested): each takes the type of the item appended, whichever it is given; an arm that
# already holds items of that type joins it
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
a3 = []
b3 = []
c3 = []
for i in range(6):
    (a3 if i % 3 == 0 else (b3 if i % 3 == 1 else c3)).append(i)
print(a3, b3, c3)
kept: list[int] = [7]
fresh = []
for i in range(3):
    (fresh if i > 0 else kept).append(i)
print(kept, fresh)
