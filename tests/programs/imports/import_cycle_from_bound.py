# Control for #1398: the module of an import cycle binds C, f and limit above the import that runs
# the from-import, which takes them as in CPython.
try:
    import cyf_ka
except ImportError:
    print("ImportError")
print("main", cyf_ka.cyf_kb.C.__name__)
