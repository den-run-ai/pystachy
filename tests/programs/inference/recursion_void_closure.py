# A nested function that calls itself before its returns, each of which returns None (one ends
# it early, and it may end without one): it returns None, as an annotation -> None makes it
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
