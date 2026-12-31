def summary():
    readings = {"mon": [12, 15], "tue": [14, 18.5], "wed": [9, 11]}
    for day in readings:
        r = readings[day]
        print(day, min(r), max(r), round(sum(r) / len(r), 2))

summary()
