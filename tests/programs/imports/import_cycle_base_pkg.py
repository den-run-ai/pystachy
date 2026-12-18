# The base read as a package's submodule attribute: from cyb_pkg import a reads the module that
# is running, and import cyb_pkg.a then cyb_pkg.a.Base finds it not attached to its package
# yet, as CPython does, though the class is made
def load() -> str:
    try:
        import cyb_pkg.a
    except AttributeError:
        return "AttributeError"
    import cyb_pkg.bad

    return cyb_pkg.bad.Bad().visit()


print(load())
