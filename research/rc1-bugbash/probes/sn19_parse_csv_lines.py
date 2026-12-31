lines = ["name,age,city", "ann,30,Paris", "bob,25,Rome"]
header = lines[0].split(",")
rows = [dict(zip(header, line.split(","))) for line in lines[1:]]
for r in rows:
    print(f"{r['name'].title()} is {int(r['age']) + 1} next year, lives in {r['city']}")
