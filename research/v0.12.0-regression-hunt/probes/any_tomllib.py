import tomllib
d = tomllib.loads('a = 1\nb = [1, 2.5]\n[t]\nx = "y"\nz = 1979-05-27\n')
print(d)
print(d["b"][1] + 1, d["t"]["x"].upper(), d["a"] * 2)
