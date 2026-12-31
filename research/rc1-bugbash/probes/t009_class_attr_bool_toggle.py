class Flags:
    debug = False

def log(msg: str) -> None:
    if Flags.debug:
        print("DEBUG", msg)

log("a")
Flags.debug = True
log("b")
f = Flags()
print(f.debug)
