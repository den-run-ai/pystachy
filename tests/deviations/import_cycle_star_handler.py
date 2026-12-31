# Documented deviation (#2285): a star import in an import cycle, where the importing module names
# a function that the other module binds only after the import that runs this one (cys_m's use()
# names late), raises ImportError for the variable Y bound below it, which CPython leaves unbound
# and raises nothing for (tests/deviations/import_cycle_star_named_late.py). An optional import's
# except ImportError around it runs its handler then, as for a from-import of a name. CPython
# prints "imported 2".
try:
    import cys_l
    print("imported", cys_l.Y)
except ImportError as e:
    print("caught", type(e).__name__)
