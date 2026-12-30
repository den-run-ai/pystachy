# An augmented assignment folded into the statement right before it (x = v; x += w) leaves the
# name bound once: later class-body values and method defaults read the result through the class,
# and the augmented value reads the class's earlier names, not the module's globals of those names.
G = 5
y = "G"


class Doc:
    doc = "a"
    doc += "b"
    copy = doc
    shout = doc + "!"
    n = 1
    n += 2
    n *= 3
    pair = [n, n + 1]
    y = "y"
    tag = "s"
    tag += y
    G = 100
    m = 1
    m += G

    def show(self, d: str = doc) -> str:
        return d + self.copy


print(Doc.doc, Doc.copy, Doc.shout, Doc.n, Doc.pair, Doc.tag, Doc.m, Doc().show(), y, G)
