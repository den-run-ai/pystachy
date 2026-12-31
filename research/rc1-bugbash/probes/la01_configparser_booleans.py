import configparser
cp = configparser.ConfigParser()
cp.read_string("[f]\na = on\nb = off\nc = 1\nd = 0\ne = TRUE\nf = No\n")
print([cp.getboolean("f", k) for k in "abcdef"])
cp.read_string("[g]\nbad = maybe\n")
try:
    cp.getboolean("g", "bad")
except ValueError as e:
    print("ValueError", e)
