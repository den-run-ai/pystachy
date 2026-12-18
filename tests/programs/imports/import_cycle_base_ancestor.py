# Each class statement of a hierarchy admitted so reads its bases where it runs, the classes
# above the one that waited too: an import in a function that runs cyb_anc_outer first finds
# its Root unbound at cyb_anc_a's Base, as CPython does, not only at the class that waited
import sys

if len(sys.argv) > 5:
    import cyb_anc_a


def load() -> str:
    try:
        import cyb_anc_outer
    except AttributeError:
        return "AttributeError"
    import cyb_anc_b

    return cyb_anc_b.Mid().visit()


print(load())
