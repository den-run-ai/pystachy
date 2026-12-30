# A from-import of a global that an import cycle runs before its module assigns it raises
# ImportError, as in CPython (#1398), and the optional import's except clause catches it.
try:
    import cyf_ga
except ImportError:
    print("ImportError")
