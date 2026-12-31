from datetime import date, timedelta
d = date(2024, 2, 28)
print(d + timedelta(days=2), (date(2025, 1, 1) - d).days, d.isoformat(), d.weekday())
