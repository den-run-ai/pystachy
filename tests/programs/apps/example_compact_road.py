import os
import tempfile
from road_compact import load_graph, distance

directory = tempfile.mkdtemp()
path = directory + "/graph.gr"
with open(path, "w") as source:
    source.write("c parallel, zero, disconnected and self edges\np sp 4 5\n")
    source.write("a 1 2 3\na 2 3 4\na 1 3 20\na 1 2 0\na 3 3 0\n")
graph = load_graph(path)
print(graph.rows(), graph.count(), graph.values(1))
for start, end in [(1, 3), (3, 1), (1, 1), (1, 4)]:
    print(distance(graph, start, end))
invalid = ["", "a 1 2 3\n", "p sp 2 1\n", "p sp 2 0\na 1 2 3\n",
           "p sp 2 1\na 0 2 3\n", "p sp 2 1\na 1 3 3\n", "p sp 2 1\na 1 2 -3\n",
           "p sp 2 0\np sp 2 0\n", "p sp 2 -1\n", "p xx 2 0\n", "p sp 2 0\nx 1 2\n"]
for data in invalid:
    with open(path, "w") as source:
        source.write(data)
    try:
        load_graph(path)
        print("unexpected acceptance")
    except ValueError as error:
        print(str(error))
with open(path, "w") as source:
    source.write("p sp 3 0\n")
empty = load_graph(path)
print(empty.count(), distance(empty, 1, 2), distance(empty, 2, 2))
os.remove(path)
os.rmdir(directory)
