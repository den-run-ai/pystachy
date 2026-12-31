rows = [("apples", 3, 0.5), ("pears", 10, 0.25), ("figs", 1, 2.0)]
header = "{:<8}|{:>5}|{:>7}"
line = "{:<8}|{:>5d}|{:>7.2f}"
print(header.format("item", "qty", "cost"))
total = 0
for name, qty, price in rows:
    cost = qty * price
    total += cost
    print(line.format(name, qty, cost))
print(("{:-^" + str(22) + "}").format(" total "))
print("{:>22.2f}".format(total))
