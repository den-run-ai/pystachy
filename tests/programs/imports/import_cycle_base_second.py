# ... and its other bases: the class that waited for cyb_sec_a's Base reads cyb_sec_r's Role
# too, unbound where a function's import runs that module first
import sys

if len(sys.argv) > 5:
    import cyb_sec_a


def load() -> str:
    try:
        import cyb_sec_r
    except AttributeError:
        return "AttributeError"
    import cyb_sec_b

    return cyb_sec_b.Mid().ping()


print(load())
