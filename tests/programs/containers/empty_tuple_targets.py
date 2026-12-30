# a, b = [], set(): each empty container takes its type from its own first fill, as a = [] does,
# also beside other items.
evens, odds = [], []
for i in range(7):
    if i % 2 == 0:
        evens.append(i)
    else:
        odds.append(i)
print(evens, odds)


def stats(xs):
    total, seen, order = 0, set(), []
    for x in xs:
        total += x
        if x not in seen:
            seen.add(x)
            order.append(x)
    return total, order, len(seen)


print(stats([3, 1, 3, 2]))


def split(words):
    short, rest = [], {}
    for w in words:
        if len(w) < 4:
            short.append(w)
        else:
            rest[w] = len(w)
    return short, rest


print(split(["ab", "abcd", "xyz", "hello"]))
