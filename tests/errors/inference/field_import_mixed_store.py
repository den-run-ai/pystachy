# error: expected int, got list[str] (compiling fieldmods.mixed.pick(bool, int, str) for the call at tests/fieldmods/mixed.py:12; compiling Pick.__init__() for the type of field 'v'
from fieldmods.mixed import Pick

print(Pick(1).v)
