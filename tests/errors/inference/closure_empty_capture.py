# error: closure_empty_capture.py:4: error: cannot infer the type of 'visited', which dfs() reads, where it is defined: annotate it (visited: set[T] = set())
def reach(graph, start):
    visited = set()
    def dfs(n):
        if n in visited:
            return
        visited.add(n)
        for m in graph[n]:
            dfs(m)
    dfs(start)
    return sorted(visited)


print(reach({1: [2], 2: []}, 1))
