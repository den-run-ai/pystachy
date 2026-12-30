# Documented deviation (#1398): a function's from-import runs where the function is called, which
# Pystachy does not check against the module's statements: here cyf_la's code calls cyf_lb.get()
# above its class C, and CPython's from-import in get() raises ImportError, which the handler
# prints. Pystachy's get() returns, and cyf_la's code goes on. (A from-import in a module's code
# is checked: tests/programs/imports/import_cycle_from_class.py.)
try:
    import cyf_la
except Exception as e:
    print(type(e).__name__)
