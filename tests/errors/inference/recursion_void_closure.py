# error: recursion_void_closure.py:10: error: cannot infer what reach.<locals>.dfs() returns: it calls itself before a return statement does; annotate its return type (-> None)
def reach(graph, start):
    visited: set[int] = set()

    def dfs(n):
        if n in visited:
            return
        visited.add(n)
        for m in graph[n]:
            dfs(m)

    dfs(start)
    return sorted(visited)


print(reach({1: [2], 2: []}, 1))
