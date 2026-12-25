from codemode import call

rows = [line.split(",") for line in call("sales_csv", "q4").splitlines()[1:]]
units = sum(int(r[2]) for r in rows)
best = max(rows, key=lambda r: int(r[2]) * float(r[3]))
print(units, best[0], best[1])
