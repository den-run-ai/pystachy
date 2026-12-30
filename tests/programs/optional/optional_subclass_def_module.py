# An imported module's optional import defines a function before a call that raises a subclass of
# ImportError (#1504): the module's except clause catches it as in CPython, and the importing module
# reads both the function and the fallback.
import loader.subimp.deflead as d

print(d.backend, d.helper())
