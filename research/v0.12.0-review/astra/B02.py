class Row(list[int]):
    pass

class Table(list[list[int]]):
    pass

class Book(list[list[list[int]]]):
    pass

rows = [[1]]
rows.append(Row([2]))

tables = [[[3]]]
tables.append(Table([[4]]))

plain = [[[5]]]
book = Book(plain)

print(type(rows[1]).__name__)
print(type(tables[1]).__name__)
print(book[0] is plain[0])
print(book[0][0][0])
