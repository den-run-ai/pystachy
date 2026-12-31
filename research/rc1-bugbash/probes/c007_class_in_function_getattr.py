def run():
    class Cfg:
        debug = False
    c = Cfg()
    setattr(c, "debug", True)
    print(getattr(c, "debug"), hasattr(c, "debug"), hasattr(c, "nope"))
    delattr(c, "debug")
    print(c.debug)

run()
