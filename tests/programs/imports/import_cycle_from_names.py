# A from-import of two names, the first bound by the import cycle's module and the second not yet:
# ImportError for the second, as in CPython (#1398); the module's code that follows never runs.
try:
    import cyf_ma
except Exception as e:
    print(type(e).__name__)
