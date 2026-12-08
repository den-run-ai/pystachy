# A submodule named guard (flagpkg.xg.guard) of a package whose code raises ImportError under an
# optional import: the program compiles and runs as CPython runs it, the package's code again on a
# second import and the submodule's once
for attempt in range(2):
    try:
        import flagpkg.xg
    except ImportError:
        print(attempt, "flagpkg.xg unavailable")
