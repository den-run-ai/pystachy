"""Pystachy runtime, the part written in the subset itself.

This file names that runtime's parts, the files of runtime_py/, in the order in which the
compiler reads them, as one module: `pystachy rt runtime.py` compiles them like a program, but
each `pys_*` function is defined under its C name with runtime.c's types (bools cross as int),
and the driver links it to runtime.c's bitcode into the cached runtime
(build/runtime-py-<L>-<K>.bc and its .o, named by a hash of what they are built from, the bytes
of this file and of each part among it). runtime.c keeps a prototype of each function moved
here. Programs call these functions exactly as they call runtime.c's, so their IR does not
change (but for an invoke inside a try, where RUNTIME says a function moved here can raise and
runtime.c's could not).

The rules for the parts: functions, imports and docstrings only (nothing runs module code); no
classes; no bools in a pys_* signature; and a function may not use the operation it implements
(math.gcd() inside pys_m_gcd would call itself). The parts share one namespace: each imports the
names it uses from another part, imports that the compiler and CPython skip, for ruff and for
readers. tools/split_runtime.py writes this file and each part's docstring and imports from its
table of sections; run it with --fix after adding a section or using a name of another part.
CPython can run the runtime too (tools/rt_cpython/rt_heap.py's load() reads the parts into one
module), where its strs hold bytes (as pystachy.py reads source files, as Latin-1).
"""
from runtime_py.numbers import *
from runtime_py.text import *
from runtime_py.bytes import *
from runtime_py.lists import *
from runtime_py.sets import *
from runtime_py.dicts import *
from runtime_py.descriptors import *
from runtime_py.dynamic import *
from runtime_py.arithmetic import *
from runtime_py.strs import *
