week = {"mon": [12, 15], "tue": [14, 18.5], "wed": [10, 11]}
for day, temps in week.items():
    print(day, sum(temps) / len(temps), max(temps))
