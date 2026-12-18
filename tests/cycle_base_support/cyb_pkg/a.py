class Base:
    def visit(self) -> str:
        return "ok"


import cyb_pkg.good  # noqa: E402

print(cyb_pkg.good.Good().visit())

import cyb_pkg.bad  # noqa: E402
