# The import that would run cyb_j first stands in a branch this run does not take, so cyb_k's
# code runs first and cyb_j's class Sub(cyb_k.Mid) finds Mid unbound, as CPython's does: the
# class statement checks its base where it runs
import sys

if len(sys.argv) > 5:
    import cyb_j


def load() -> str:
    try:
        import cyb_k
    except AttributeError:
        return "AttributeError"
    return cyb_k.Mid().visit() + " " + cyb_k.cyb_j.Sub().visit()


print(load())
