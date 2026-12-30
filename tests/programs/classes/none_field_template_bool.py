# #2283: a class template's special method (__bool__) compiles is_active() as the specialization is
# made, before prepare() stores a list in a field that __init__ set to None: that read is
# provisional, and the pass compiled again with the field's type from the start, list[int] | None.
class TS:
    def __init__(self, graph=None):
        self._node2info = {}
        self._ready_nodes = None
        if graph is not None:
            for node in graph:
                self._node2info[node] = 0

    def prepare(self):
        self._ready_nodes = [i for i in self._node2info]

    def is_active(self):
        if self._ready_nodes is None:
            raise ValueError("prepare() first")
        return bool(self._ready_nodes)

    def __bool__(self):
        return self.is_active()


ts = TS([2, 9])
ts.prepare()
print(ts._ready_nodes, ts.is_active())
