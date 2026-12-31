week = {"mon": [12, 15], "tue": [14, 18.5]}
print(week, [type(x).__name__ for x in week["mon"]], [type(x).__name__ for x in week["tue"]])
print(week["mon"][0] / 4, week["mon"][0] // 4, week["tue"][1] // 4)
