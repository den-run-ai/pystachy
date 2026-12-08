# error: typed JSON schema: use a module-level decoder import and a direct call with a static schema
def read():
    from pystachy_json import decode
    return decode('1', int)
print(read())
