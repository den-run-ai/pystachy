import configparser
cp = configparser.ConfigParser()
cp.read_string("[db]\nport = 5432\nhost = h\n")
sec = cp["db"]
print(sec.get("host"), sec.getint("port"), sec.get("missing", "dflt"), sec.name, sorted(sec.keys()))
sec["user"] = "admin"
print(cp.get("db", "user"), "user" in sec, len(sec))
