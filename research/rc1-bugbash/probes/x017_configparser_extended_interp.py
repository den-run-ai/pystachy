import configparser
cp = configparser.ConfigParser(interpolation=configparser.ExtendedInterpolation())
cp.read_string("[paths]\nroot = /srv\n[app]\nhome = ${paths:root}/app\nlogs = ${home}/logs\n")
print(cp["app"]["logs"])
