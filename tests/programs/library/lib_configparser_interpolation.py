# configparser's interpolations (CPython's module, adapted: lib/configparser.py): BasicInterpolation
# with %(name)s from the section, DEFAULT and vars, and %%; ExtendedInterpolation with ${name},
# ${section:name} and $$; RawConfigParser and interpolation=None, which keep values as they are;
# a subclass of Interpolation; raw=True; set()'s check of the syntax; and the errors of a missing
# key, bad syntax and too deep a substitution, with CPython's messages
import configparser

basic = configparser.ConfigParser(defaults={'port': 8080})
basic.read_string("""
[web]
url = http://x:%(port)s/%(path)s
path = index.html
pct = 100%%
""")
print(basic.get('web', 'url'), basic.get('web', 'pct'), basic.get('web', 'url', raw=True))
print(basic.get('web', 'url', vars={'port': 9}), basic.items('web', vars={'Path': 'a.html'}))
print(basic.items('web', raw=True))

ext = configparser.ConfigParser(interpolation=configparser.ExtendedInterpolation())
ext.read_string("""
[Common]
home_dir: /Users
library_dir: ${home_dir}/Library
cost = $$80

[Frameworks]
path: ${Common:library_dir}/Frameworks
""")
print(ext.get('Frameworks', 'path'), ext['Common']['cost'], ext.items('Common'))

raw = configparser.RawConfigParser()
raw.read_string("[s]\nv = %(x)s 100%\n")
raw.set('s', 'n', 'free %')
print(raw.get('s', 'v'), raw.get('s', 'n'), raw.items('s'))
plain = configparser.ConfigParser(interpolation=None)
plain.read_string("[s]\nv = %(x)s ${y} 50%\n")
print(plain.get('s', 'v'))


class Upper(configparser.Interpolation):
    def before_get(self, parser, section, option, value, defaults):
        return value.upper()


up = configparser.ConfigParser(interpolation=Upper())
up.read_string("[s]\nname = pystachy\n")
print(up.get('s', 'name'), up.get('s', 'name', raw=True), up['s']['name'])


def show(text: str, option: str) -> None:
    c = configparser.ConfigParser()
    c.read_string(text)
    try:
        print(c.get('s', option))
    except configparser.InterpolationError as e:
        print(type(e).__name__, '|', e, '|', e.option, e.section)


show("[s]\na = %(nope)s\n", 'a')
show("[s]\na = 100%\n", 'a')
show("[s]\na = %(b\n", 'a')
show("[s]\na = %(b)s\nb = %(a)s\n", 'a')
try:
    c = configparser.ConfigParser()
    c.add_section('s')
    c.set('s', 'a', '50%')
except ValueError as e:
    print('ValueError', e)
try:
    ext.set('Common', 'bad', '$x')
except ValueError as e:
    print('ValueError', e)
e2 = configparser.ConfigParser(interpolation=configparser.ExtendedInterpolation())
e2.read_string("[s]\na = ${x:y:z}\nb = ${nope:q}\n")
for name in ('a', 'b'):
    try:
        e2.get('s', name)
    except configparser.InterpolationError as e:
        print(type(e).__name__, '|', e)
