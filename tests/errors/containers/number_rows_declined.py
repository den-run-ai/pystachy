# error: number_rows_declined.py:4: error: expected int, got float
# (rows of numbers are lists of int | float only where the rest of the code compiles so: range()
# takes no float, and the display is typed by its first row, as before)
rows = [[3, 2], [2.5], [1]]
for i in range(rows[0][0]):
    print(i)
