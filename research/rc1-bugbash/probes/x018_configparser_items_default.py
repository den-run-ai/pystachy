import configparser
cp = configparser.ConfigParser(defaults={"color": "blue"})
cp.read_string("[a]\nsize = 3\n[b]\ncolor = red\n")
print(cp.items("a"), cp.items("b"), cp.defaults())
print(cp.getint("a", "size", fallback=0), cp.getint("b", "size", fallback=-1))
