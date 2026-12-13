from pair_rows import PairRows

rows = PairRows(11, 40)
expected: list[list[tuple[int, int]]] = [[] for _ in range(11)]
for i in range(97):
    row = (i * 7) % 11
    edge = rows.append(row, i - 50, i * 3)
    assert edge == i
    expected[row].append((i - 50, i * 3))
for row in range(11):
    assert rows.values(row) == expected[row]
print(rows.rows(), rows.count(), rows.storage_words())
alias = rows
alias.append(0, -1, -2)
exported = rows.values(0)
exported.clear()
print(rows.values(0))
for row in [-1, 11]:
    try:
        rows.append(row, 1, 2)
    except IndexError as error:
        print(str(error))
for edge in [-1, 98]:
    try:
        rows.pair(edge)
    except IndexError as error:
        print(str(error))
print(rows.count())
