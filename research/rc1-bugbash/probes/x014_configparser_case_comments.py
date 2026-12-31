import configparser
cp = configparser.ConfigParser()
cp.read_string("""
# comment
[Main]
Name = Value
; another
Multi = line one
  line two
empty =
""")
print(cp.sections(), cp["Main"]["name"], repr(cp["Main"]["multi"]), repr(cp["Main"]["empty"]), "NAME" in cp["Main"])
