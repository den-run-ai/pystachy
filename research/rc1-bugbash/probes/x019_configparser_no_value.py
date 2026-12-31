import configparser
cp = configparser.ConfigParser(allow_no_value=True)
cp.read_string("[flags]\nverbose\nlevel = 2\n")
print(cp.get("flags", "verbose"), cp.get("flags", "level"), cp.options("flags"))
