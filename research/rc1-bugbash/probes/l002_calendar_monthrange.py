import calendar
for y, m in [(2024, 2), (2023, 2), (2025, 12)]:
    print(calendar.monthrange(y, m), calendar.weekday(y, m, 1))
print(calendar.monthcalendar(2025, 1)[0])
