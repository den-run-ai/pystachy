# An imported module's class that declares an Iterable field (mypy/errors.py's ErrorInfo, #1404)
# is an ordinary class: the classes whose annotations name it are no templates either, here a
# watcher hierarchy taking a callable of it and the lists that hold both.
import itertools

from iterable_field_support import reports
from iterable_field_support.reports import ErrorInfo, Errors, IterationErrorWatcher


def late(file: str, info: ErrorInfo) -> bool:
    return info.line > 50 and file == "f"


e = Errors()
w = IterationErrorWatcher(e, filter_errors=late)
quiet = reports.ErrorWatcher(e)
e._watchers.append(w)
e._watchers.append(quiet)
live = [4, 5]
a = e.report(3, "a")
b = e.report(4, "b", live)
c = e.report(9, "c", range(9, 11))
d = e.report(12, "d", (12, 13), "note")
f = e.report(60, "dropped", [1])
g = e.report(14, "g", itertools.chain([14], range(20, 22)))
h = e.again(b)
live.append(6)
print([i.span() for i in e.infos], w.seen, len(e.infos))
print(f.span(), f in e.infos, g.span(), g.span())
print(h.origin_span is live, b.origin_span is h.origin_span, h.line, h.span())
print(d.parent_error is c, d.parent_error.message if d.parent_error else "", a.parent_error, d.import_ctx)
print(reports.plural(len(e.infos), "error"), type(d).__name__, isinstance(w, reports.ErrorWatcher))
infos: dict[int, ErrorInfo] = {i.line: i for i in e.infos}
print(sorted(infos), sum(sum(i.origin_span) for i in infos.values() if i is not g))
only = IterationErrorWatcher(Errors(), filter_errors=True)
print(only.seen, only.on_error("x", a), only.seen)
loc = reports.Located("m.py", range(1, 3))
places: list[reports.Origin] = [reports.Origin("o.py"), loc]
print(isinstance(loc, reports.Origin), issubclass(reports.Located, reports.Origin), loc.kind, [p.where() for p in places])
