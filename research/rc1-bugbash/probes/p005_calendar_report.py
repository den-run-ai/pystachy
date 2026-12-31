import calendar

def busy_days(year, month, every):
    days = []
    for week in calendar.monthcalendar(year, month):
        for i, d in enumerate(week):
            if d and i == every:
                days.append(d)
    return days

print(busy_days(2026, 3, calendar.MONDAY))
print(calendar.month_name[3], len(busy_days(2026, 3, calendar.FRIDAY)))
