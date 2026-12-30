# Documented deviation (#2285): a star import in an import cycle, where the importing module names
# a function, class or module that the other module binds only after the import that runs this
# one (cys_f's use() names late), takes that module's names as they are when its code ends: its
# variable Y, which CPython leaves unbound, raises ImportError there. CPython prints 1 and goes on.
# (Where the importing module names none: tests/programs/imports/import_cycle_star.py.)
try:
    import cys_e
    print("imported")
except Exception as e:
    print(type(e).__name__)
