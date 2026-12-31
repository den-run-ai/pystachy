import calendar
c = calendar.Calendar(firstweekday=0)
y = c.yeardatescalendar(2024, width=4)
print(len(y), len(y[0]), y[0][0][0][0], y[-1][-1][-1][-1])
print(list(c.itermonthdays3(2024, 12))[-3:])
