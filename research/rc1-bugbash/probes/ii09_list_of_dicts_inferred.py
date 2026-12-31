def make():
    rows = []
    for i in range(3):
        rows.append({"id": i, "sq": i * i})
    return rows

r = make()
print(r, [x["sq"] for x in r])
