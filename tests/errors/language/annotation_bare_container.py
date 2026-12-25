# error: unsupported type annotation
# A bare container annotation names no item type. Only a module that opts in to dynamic Any takes
# it as the container of Any items (tests/programs/inference/dynany_bare_containers.py).
def size(items: list) -> int:
    return len(items)


print(size([1, 2]))
