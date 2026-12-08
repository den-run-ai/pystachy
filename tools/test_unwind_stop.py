"""An exception's unwinding that stops short of the stack's end says where it stopped (#1924).

libgcc ends a forced unwind at a frame that no FDE covers as it ends one at the stack's end, so a try
past that frame does not catch the exception. Under the JIT, a program calls a C library that raises
through the runtime the JIT loaded (pys_fail): built with unwind tables, the try catches it; built
without, the unwinding stops in the library, and the runtime reports that frame before the
exception's own line. An exception that nothing catches, which the unwinding takes to the stack's
end, reports its line alone.
"""
from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = '''/* raises ValueError through the runtime that the JIT loaded (global in the process) */
extern void pys_fail(const char *m) __attribute__((noreturn));
void raise_through_c(void) { pys_fail("ValueError: raised in C"); }
'''
PROGRAM = '''from ffi import extern


@extern({library!r})
def raise_through_c() -> None: ...


try:
    raise_through_c()
except ValueError as e:
    print("caught", e)
'''
UNCAUGHT = '''import sys

try:
    print("before")
except ValueError:
    print("not here")
raise ValueError("nothing catches " + sys.argv[1])
'''
STOPPED = re.compile(
    r"pystachy: internal error: an exception's unwinding stopped short \(reason 5\) at 0x[0-9a-f]+ \((?P<at>[^)]*)\), "
    r"CFA 0x[0-9a-f]+; a second walk \(reason 5\) stopped after \d+ frames at 0x[0-9a-f]+ \((?P<again>[^)]*)\), "
    r"the caller of 0x[0-9a-f]+ \([^)]*\) \(#1924\)")


@unittest.skipUnless(sys.platform.startswith('linux') and sys.maxsize > 2**32, 'checks libgcc\'s unwinder on 64-bit Linux')
class UnwindStopTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.env = {key: value for key, value in os.environ.items()
                    if not key.startswith('PYSTACHY_') or key == 'PYSTACHY_LLVM'}
        self.env.update(PYSTACHY_HOME=str(ROOT), PYSTACHY_IRCHECK='1')

    def tool(self, name):
        directory = self.env.get('PYSTACHY_LLVM', '')
        found = str(Path(directory) / name) if directory else shutil.which(name)
        if not found or not Path(found).is_file():
            self.skipTest(f'{name} is required to run programs')
        return found

    def run_program(self, name, text, *args):
        source = self.directory / f'{name}.py'
        source.write_text(text)
        return subprocess.run([sys.executable, '-m', 'pystachy', 'run', str(source), *args], cwd=ROOT,
                              env=self.env, capture_output=True, text=True, timeout=300)

    def through(self, name, flags):
        library = self.directory / f'lib{name}.so'
        (self.directory / 'raise.c').write_text(LIBRARY)
        subprocess.run([self.tool('clang'), '-shared', '-fPIC', '-O0', *flags, str(self.directory / 'raise.c'),
                        '-o', str(library)], capture_output=True, check=True, timeout=120)
        return self.run_program(name, PROGRAM.format(library=str(library))), library

    def test_a_try_catches_what_a_library_with_unwind_tables_raises(self):
        self.tool('lli')
        result, _ = self.through('tables', [])
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, 'caught raised in C\n', ''))

    def test_an_unwinding_stopped_in_a_frame_without_unwind_tables_names_it(self):
        self.tool('lli')
        result, library = self.through('notables', ['-fno-asynchronous-unwind-tables', '-fno-unwind-tables'])
        # the try is past the frame that cannot be unwound: the program ends as though nothing caught it
        self.assertEqual((result.returncode, result.stdout), (1, ''), result.stderr)
        lines = result.stderr.splitlines()
        self.assertEqual(len(lines), 2, result.stderr)
        stopped = STOPPED.fullmatch(lines[0])
        self.assertIsNotNone(stopped, lines[0])
        # each walk stops at the return address in the library's function, which no FDE covers: the
        # library and the offset there, which addr2line reads
        for where in (stopped['at'], stopped['again']):
            self.assertRegex(where, '^' + re.escape(str(library)) + r'\+0x[0-9a-f]+$')
        self.assertEqual(lines[1], 'ValueError: raised in C')

    def test_an_exception_that_nothing_catches_reports_its_line_alone(self):
        self.tool('lli')
        result = self.run_program('uncaught', UNCAUGHT, 'here')
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         (1, 'before\n', 'ValueError: nothing catches here\n'))


if __name__ == '__main__':
    unittest.main()
