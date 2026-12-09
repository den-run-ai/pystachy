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
import platform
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


@unittest.skipUnless(sys.platform.startswith('linux') and sys.maxsize > 2**32 and platform.libc_ver()[0] == 'glibc',
                     'checks libgcc\'s unwinder on 64-bit Linux with glibc')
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

    def run_program(self, name, text, *args, preload=None):
        source = self.directory / f'{name}.py'
        source.write_text(text)
        env = dict(self.env, LD_PRELOAD=str(preload)) if preload else self.env
        return subprocess.run([sys.executable, '-m', 'pystachy', 'run', str(source), *args], cwd=ROOT,
                              env=env, capture_output=True, text=True, timeout=300)

    def other_unwinders(self):
        # LLVM's libunwind and the nongnu one, where installed: preloaded, each serves the runtime's
        # _Unwind_* calls in place of libgcc's
        llvm = self.env.get('PYSTACHY_LLVM')
        directories = [Path(llvm).parent / 'lib'] if llvm else []
        directories += [Path('/usr/lib') / f'{platform.machine()}-linux-gnu', Path('/usr/lib64'), Path('/usr/lib')]
        found = []
        for name in ('libunwind.so.1', 'libunwind.so.8'):
            found += [directory / name for directory in directories if (directory / name).is_file()][:1]
        return found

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

    def test_other_unwinders_leave_an_uncaught_exception_its_line(self):
        # LLVM's libunwind and the nongnu one return _URC_FATAL_PHASE2_ERROR at the stack's end (the
        # nongnu one, under lli, without telling the stop function that it ended there), so their walks
        # are not checked. Preloaded, each serves the _Unwind_* calls of an AOT executable and of lli
        # (where LLVM's cannot take JITLink's FDEs, and says so: a try in JIT code would not catch)
        self.tool('lli')
        unwinders = self.other_unwinders()
        if not unwinders:
            self.skipTest('neither LLVM\'s libunwind nor the nongnu one is installed')
        source, executable = self.directory / 'uncaught.py', self.directory / 'uncaught'
        source.write_text(UNCAUGHT)
        build = subprocess.run([sys.executable, '-m', 'pystachy', 'build', str(source), '-o', str(executable)],
                               cwd=ROOT, env=self.env, capture_output=True, text=True, timeout=600)
        self.assertEqual(build.returncode, 0, build.stderr)
        for unwinder in unwinders:
            aot = subprocess.run([str(executable), 'here'], env=dict(self.env, LD_PRELOAD=str(unwinder)),
                                 capture_output=True, text=True, timeout=120)
            jit = self.run_program('uncaught', UNCAUGHT, 'here', preload=unwinder)
            for mode, result in (('aot', aot), ('jit', jit)):
                with self.subTest(unwinder=str(unwinder), mode=mode):
                    self.assertEqual((result.returncode, result.stdout), (1, 'before\n'), result.stderr)
                    self.assertNotIn('unwinding stopped short', result.stderr)
                    self.assertEqual(result.stderr.splitlines()[-1:], ['ValueError: nothing catches here'], result.stderr)

if __name__ == '__main__':
    unittest.main()
