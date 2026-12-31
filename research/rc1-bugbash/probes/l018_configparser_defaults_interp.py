import configparser
cp = configparser.ConfigParser()
cp.read_string("""
[DEFAULT]
root = /srv
[app]
path = %(root)s/app
""")
print(cp["app"]["path"], list(cp["app"].keys()))
