import configparser
cp = configparser.ConfigParser(strict=False)
cp.read_string("[a]\nx = 1\nx = 2\n[a]\ny = 3\n")
print(cp.items("a"))
