# error: empty_ifexp_receiver_alias.py:10: error: expected int, got str (compiling add(str) for the call at
# odds, filled through the conditional receiver with ints, is filled through an alias with a str
# too: no annotation of the alias alone types the list it holds, so the error names none
odds = []
evens = []
ys = odds


def add(v):
    ys.append(v)


for i in range(4):
    (evens if i % 2 == 0 else odds).append(i)
add("s")
print(evens, odds, ys)
