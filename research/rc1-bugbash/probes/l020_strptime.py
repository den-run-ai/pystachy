from datetime import datetime
d = datetime.strptime("2024-03-15 13:45:10", "%Y-%m-%d %H:%M:%S")
print(d, d.year, d.weekday(), d.strftime("%d/%m/%y"))
try:
    datetime.strptime("2024-13-01", "%Y-%m-%d")
except ValueError as e:
    print("ValueError")
