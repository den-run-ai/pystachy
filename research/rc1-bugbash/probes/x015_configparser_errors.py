import configparser
cp = configparser.ConfigParser()
try:
    cp.read_string("[a]\nx=1\n[a]\ny=2\n")
except configparser.DuplicateSectionError as e:
    print("DuplicateSectionError", e)
cp2 = configparser.ConfigParser()
cp2.read_string("[s]\nk = %(missing)s\n")
try:
    cp2.get("s", "k")
except configparser.InterpolationMissingOptionError as e:
    print("InterpolationMissingOptionError")
try:
    cp2.get("nosec", "k")
except configparser.NoSectionError as e:
    print("NoSectionError", e)
