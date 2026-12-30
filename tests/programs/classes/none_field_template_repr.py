# #2283: as none_field_template_bool, through __repr__ instead of __bool__.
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

    def __repr__(self):
        return f"TS({self.is_active()})"


ts = TS([2, 9])
ts.prepare()
print(ts._ready_nodes, ts.is_active(), repr(ts))
