import calendar
html = calendar.HTMLCalendar(firstweekday=0).formatmonth(2025, 2)
print(html.count("<tr>"), html.count('class="mon"'), len(html.splitlines()))
