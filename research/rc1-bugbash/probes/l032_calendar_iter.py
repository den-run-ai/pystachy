import calendar
c = calendar.Calendar()
days = [d for d in c.itermonthdays(2024, 2) if d]
print(len(days), days[-1])
print(list(c.iterweekdays()))
