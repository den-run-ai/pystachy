def by(field: int):
    return lambda row: row[field]

rows = [(3, "c"), (1, "z"), (2, "a")]
print(sorted(rows, key=by(0)), sorted(rows, key=by(1)))
