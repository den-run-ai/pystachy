# configparser (CPython's module, adapted: lib/configparser.py): ConfigParser reading a string
# with comments, a DEFAULT section and a multiline value; sections(), has_section(), options(),
# get() and getint(), getfloat() and getboolean() with fallbacks; section proxies (indexing,
# get*(), len(), iteration, name and parser); items(); set(), assigning a section, removing
# options and sections, write() with and without spaces around delimiters, and the errors of
# missing sections and options and of a duplicate or DEFAULT section, with CPython's results
import configparser
import io

SRC = """
# a comment
[DEFAULT]
ServerAliveInterval = 45
Compression = yes
CompressionLevel = 9

[forge.example]
User = hg

[topsecret.server.example]
Port = 50022
ForwardX11 = no
multi = first line
    second line

    after blank ; not a comment
"""

cp = configparser.ConfigParser()
cp.read_string(SRC)
print(cp.sections())
print(cp.has_section('forge.example'), cp.has_section('DEFAULT'), 'forge.example' in cp, 'nope' in cp)
print(cp.options('topsecret.server.example'))
print(repr(cp.get('topsecret.server.example', 'multi')))
print(cp['forge.example']['user'], cp['forge.example'].get('compression'), cp['forge.example'].getint('compressionlevel'))
print(cp.getboolean('topsecret.server.example', 'forwardx11'), cp.getfloat('DEFAULT', 'serveraliveinterval'))
print(cp.get('forge.example', 'missing', fallback='fb'), cp.getint('forge.example', 'missing', fallback=7))
print(cp['forge.example'].get('missing'), cp['forge.example'].get('missing', 'x'))
print(cp.items('forge.example'))
print(sorted(cp['topsecret.server.example']), len(cp['forge.example']), len(cp))
print(list(cp), list(cp.keys()), [s.name for s in cp.values()])
print(cp['forge.example'], cp['forge.example'].name, cp['forge.example'].parser is cp)
cp.set('forge.example', 'User', 'git')
cp['new'] = {'a': '1', 'B': 'two'}
cp['new']['c'] = '%%percent'
print(cp.get('new', 'b'), cp.get('new', 'c'), cp.get('new', 'c', raw=True))
print(cp.remove_option('new', 'a'), cp.remove_option('new', 'zz'), cp.remove_section('forge.example'), cp.remove_section('zz'))
del cp['new']['b']
out = io.StringIO()
cp.write(out)
print(out.getvalue())
out = io.StringIO()
cp.write(out, space_around_delimiters=False)
print(out.getvalue().splitlines()[:3])
try:
    cp.get('zz', 'a')
except configparser.Error as e:
    print(type(e).__name__, e)
try:
    cp.get('topsecret.server.example', 'zz')
except configparser.Error as e:
    print(type(e).__name__, e)
try:
    cp.add_section('topsecret.server.example')
except configparser.Error as e:
    print(type(e).__name__, e)
try:
    cp.add_section('DEFAULT')
except ValueError as e:
    print(type(e).__name__, e)
try:
    cp.getint('topsecret.server.example', 'multi')
except ValueError as e:
    print(type(e).__name__, e)
