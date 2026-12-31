import calendar
c = calendar.TextCalendar(calendar.SUNDAY)
print(c.formatmonth(2026, 1))
print(list(calendar.day_abbr)[:3], calendar.month_name[3])
