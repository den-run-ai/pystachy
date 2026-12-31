import calendar
c = calendar.TextCalendar(firstweekday=6)
print(c.formatmonth(2025, 2, w=3))
print(c.formatweekheader(2))
print(calendar.monthdays2calendar(2025, 2)[0])
