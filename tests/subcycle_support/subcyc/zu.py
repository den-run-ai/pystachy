# zu reads zl through the package before its import of zl has run, and while zl's code, which
# takes zu by a from-import, calls back into it (a circular import)
import subcyc


def peek() -> str:
    try:
        return str(subcyc.zl.N[0])
    except AttributeError as e:
        return f"AttributeError: {e}"


print("zu before:", peek())
import subcyc.zl

print("zu after:", peek())
