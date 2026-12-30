# A from-import that an import cycle runs before its module's class statement has run raises
# ImportError, as in CPython (#1398): cyf_ca imports cyf_cb above class C, and cyf_cb takes C.
# The optional import's except clause catches it; a later import runs both modules' code again,
# from cyf_cb this time, and C is bound by then.
try:
    import cyf_ca
except ImportError:
    print("ImportError")
import cyf_cb

print("main", cyf_cb.C.__name__)
