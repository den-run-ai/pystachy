# #2283: a subclass's special method (__len__) reads the base's field, given None by __init__.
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


class Sub(TS):
    def size(self):
        if self._ready_nodes is None:
            return -1
        return len(self._ready_nodes)

    def __len__(self):
        return self.size()


ts = Sub([2, 9])
ts.prepare()
print(ts._ready_nodes, ts.is_active(), ts.size(), len(ts))
