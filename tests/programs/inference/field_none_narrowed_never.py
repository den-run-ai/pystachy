# A field of a class template that the program only ever gives None, read under a test that
# narrows it to None, stays None: no later store gives it another type (#2283)
class TS:
    def __init__(self, graph=None):
        self._node2info = {}
        self._ready_nodes = None
        if graph is not None:
            for node in graph:
                self._node2info[node] = 0

    def is_active(self):
        if self._ready_nodes is None:
            raise ValueError("prepare() first")
        return bool(self._ready_nodes)

    def __bool__(self):
        return self.is_active()


ts = TS([2, 9])
try:
    print(bool(ts))
except ValueError as e:
    print("ValueError", e)
print(ts._ready_nodes, len(ts._node2info))
