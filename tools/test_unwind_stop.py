"""An exception's unwinding that stops short of the stack's end says where it stopped (#1924).

libgcc ends a forced unwind at a frame that no FDE covers as it ends one at the stack's end, so a try
past that frame does not catch the exception. Under the JIT, a program calls a C library that raises
through the runtime the JIT loaded (pys_fail): built with unwind tables, the try catches it; built
without, the unwinding stops in the library, and the runtime reports that frame before the
exception's own line. An exception that nothing catches, which the unwinding takes to the stack's
end, reports its line alone. A preloaded library that serves the runtime's _Unwind_ForcedUnwind
and _Unwind_GetLanguageSpecificData stands in for the other ends a walk can come to: libgcc gives
up (its result, without a walk, or an LSDA that pys_personality cannot read), or the walk reaches
the stack's end past a handler (a walk that no landing pad takes), which a second walk finds, also
where the walk's result is lost, as AArch64's libgcc 14 loses it (GCC PR target/114843). A report
gives the reason that the walk's end implies, and the result where that differs.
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
RETURNED = r"(?P<returned>; _Unwind_ForcedUnwind returned -?\d+)?"
LOST = platform.machine() in ('aarch64', 'arm64')   # (libgcc 14 there returns no reason: GCC PR target/114843)
STOPPED = re.compile(
    r"pystachy: internal error: an exception's unwinding stopped short \(reason 5" + RETURNED + r"\) at 0x[0-9a-f]+ \((?P<at>[^)]*)\), "
    r"CFA 0x[0-9a-f]+; a second walk \(reason 5\) stopped after \d+ frames at 0x[0-9a-f]+ \((?P<again>[^)]*)\), "
    r"the caller of 0x[0-9a-f]+ \([^)]*\) \(#1924\)")


CAUGHT = '''import sys


def fail(what: str) -> None:  # (a raise in its try's own frame needs no unwinding)
    raise ValueError(what)


try:
    fail("caught " + sys.argv[1])
except ValueError as e:
    print("caught", e)
'''
PASSED_BY = '''import sys


def fail(what: str) -> None:
    raise ValueError(what)


try:
    try:
        fail("inner " + sys.argv[1])
    except KeyError:
        print("not here")
finally:
    print("finally")
'''
SHIM = '''/* serves the runtime's _Unwind_ForcedUnwind and _Unwind_GetLanguageSpecificData, as an unwinder
   other than libgcc would: with UW_RESULT, the first forced unwind of a Pystachy exception gives
   that result back, without a walk, or with UW_WALK after libgcc's walk to the stack's end as an
   exception of another class, which pys_personality takes no landing pad for; with UW_LSDA, each
   frame's LSDA starts with an encoding that does not exist. Otherwise each call goes on to
   libgcc's */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdlib.h>
#include <unwind.h>
static void *next(const char *name) {
  void *f = dlsym(RTLD_NEXT, name);
  return f ? f : dlsym(dlopen("libgcc_s.so.1", RTLD_NOW), name);
}
_Unwind_Reason_Code _Unwind_ForcedUnwind(struct _Unwind_Exception *e, _Unwind_Stop_Fn stop, void *arg) {
  static int faked;
  _Unwind_Reason_Code (*f)(struct _Unwind_Exception *, _Unwind_Stop_Fn, void *) = next("_Unwind_ForcedUnwind");
  const char *r = getenv("UW_RESULT");
  if (r && *r && !faked && e->exception_class == 0x5059535441434859ULL) {
    faked = 1;
    if (getenv("UW_WALK")) { e->exception_class = 0; f(e, stop, arg); e->exception_class = 0x5059535441434859ULL; }
    return (_Unwind_Reason_Code)atoi(r);
  }
  return f(e, stop, arg);
}
void *_Unwind_GetLanguageSpecificData(struct _Unwind_Context *ctx) {
  static const unsigned char bad[] = {0x07};   /* (DW_EH_PE 7: no such format) */
  void *(*f)(struct _Unwind_Context *) = next("_Unwind_GetLanguageSpecificData");
  void *p = f(ctx);
  return p && getenv("UW_LSDA") ? (void *)bad : p;
}
'''
PLACE = r"0x[0-9a-f]+ \((?:[^)]*)\)"
PASSED = re.compile(
    r"pystachy: internal error: an exception's unwinding reached the stack's end after \d+ frames, past a handler: "
    r"a second walk finds a landing pad for it \d+ frames in, at 0x[0-9a-f]+ \((?P<at>[^)]*)\), CFA 0x[0-9a-f]+ \(#1924\)")
FAILED = re.compile(
    r"pystachy: internal error: an exception's unwinding failed \(reason 2" + RETURNED + r"\) (?:at its first frame|after \d+ frames, the last at "
    r"(?P<last>0x[0-9a-f]+) \([^)]*\))(?:; pys_personality could not read the LSDA of the frame at (?P<bad>0x[0-9a-f]+) "
    r"\([^)]*\) \(runtime\.c:\d+\))?; a second walk \(reason 5\) stopped after \d+ frames at the stack's end, the caller of "
    + PLACE + r" \(#1924\)")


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

    def run_program(self, name, text, *args, preload=None, **extra):
        source = self.directory / f'{name}.py'
        source.write_text(text)
        env = dict(self.env, LD_PRELOAD=str(preload), **extra) if preload else self.env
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

    def through(self, name, flags, preload=None, **extra):
        library = self.directory / f'lib{name}.so'
        (self.directory / 'raise.c').write_text(LIBRARY)
        subprocess.run([self.tool('clang'), '-shared', '-fPIC', '-O0', *flags, str(self.directory / 'raise.c'),
                        '-o', str(library)], capture_output=True, check=True, timeout=120)
        return self.run_program(name, PROGRAM.format(library=str(library)), preload=preload, **extra), library

    def stopped_in(self, result, library):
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
        return stopped

    def test_a_try_catches_what_a_library_with_unwind_tables_raises(self):
        self.tool('lli')
        result, _ = self.through('tables', [])
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, 'caught raised in C\n', ''))

    def test_an_unwinding_stopped_in_a_frame_without_unwind_tables_names_it(self):
        self.tool('lli')
        stopped = self.stopped_in(*self.through('notables', ['-fno-asynchronous-unwind-tables', '-fno-unwind-tables']))
        if not LOST:
            self.assertIsNone(stopped['returned'], stopped[0])

    def test_an_unwinding_stopped_whose_result_is_lost_gives_the_reason_its_end_implies(self):
        # (as AArch64's libgcc 14 returns the low half of the exception's address)
        self.tool('lli')
        stopped = self.stopped_in(*self.through('notables', ['-fno-asynchronous-unwind-tables', '-fno-unwind-tables'],
                                                preload=self.shim(), UW_RESULT='-909967152', UW_WALK='1'))
        self.assertEqual(stopped['returned'], '; _Unwind_ForcedUnwind returned -909967152', stopped[0])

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
                    self.assertNotIn('internal error', result.stderr)
                    self.assertEqual(result.stderr.splitlines()[-1:], ['ValueError: nothing catches here'], result.stderr)

    def shim(self):
        library = self.directory / 'libfake.so'
        (self.directory / 'shim.c').write_text(SHIM)
        subprocess.run([self.tool('clang'), '-shared', '-fPIC', '-O1', str(self.directory / 'shim.c'), '-o', str(library),
                        '-ldl'], capture_output=True, check=True, timeout=120)
        return library

    def test_the_shim_alone_changes_nothing(self):
        # (a negative control: what the shim passes on to libgcc catches as before)
        self.tool('lli')
        result = self.run_program('caught', CAUGHT, 'here', preload=self.shim())
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, 'caught caught here\n', ''))

    def test_a_handler_the_walk_passed_is_found_by_a_second(self):
        self.tool('lli')
        # a walk to the stack's end that passed the try's frame, as #1924's did
        result = self.run_program('caught', CAUGHT, 'here', preload=self.shim(), UW_RESULT='5', UW_WALK='1')
        self.assertEqual((result.returncode, result.stdout), (1, ''), result.stderr)
        lines = result.stderr.splitlines()
        self.assertEqual(len(lines), 2, result.stderr)
        self.assertIsNotNone(PASSED.fullmatch(lines[0]), lines[0])
        self.assertEqual(lines[1], 'ValueError: caught here')

    def test_a_walk_that_fails_says_where(self):
        self.tool('lli')
        result = self.run_program('caught', CAUGHT, 'here', preload=self.shim(), UW_RESULT='2')
        self.assertEqual((result.returncode, result.stdout), (1, ''), result.stderr)
        lines = result.stderr.splitlines()
        self.assertEqual(len(lines), 2, result.stderr)
        failed = FAILED.fullmatch(lines[0])
        self.assertIsNotNone(failed, lines[0])
        self.assertIn('at its first frame', lines[0])
        self.assertIsNone(failed['bad'], lines[0])
        self.assertIsNone(failed['returned'], lines[0])
        self.assertEqual(lines[1], 'ValueError: caught here')

    def test_a_walk_that_fails_whose_result_is_lost_gives_the_reason_its_end_implies(self):
        self.tool('lli')
        result = self.run_program('caught', CAUGHT, 'here', preload=self.shim(), UW_RESULT='-274464560')
        self.assertEqual((result.returncode, result.stdout), (1, ''), result.stderr)
        lines = result.stderr.splitlines()
        self.assertEqual(len(lines), 2, result.stderr)
        failed = FAILED.fullmatch(lines[0])
        self.assertIsNotNone(failed, lines[0])
        self.assertEqual(failed['returned'], '; _Unwind_ForcedUnwind returned -274464560', lines[0])
        self.assertIn('at its first frame', lines[0])
        self.assertEqual(lines[1], 'ValueError: caught here')

    def test_a_walk_whose_result_is_lost_is_known_by_its_end(self):
        # AArch64's libgcc 14 returns the low half of the exception's address, not _URC_END_OF_STACK
        # (#1924): the second walk still finds the handler that the first passed
        self.tool('lli')
        result = self.run_program('caught', CAUGHT, 'here', preload=self.shim(), UW_RESULT='-428009248', UW_WALK='1')
        self.assertEqual((result.returncode, result.stdout), (1, ''), result.stderr)
        lines = result.stderr.splitlines()
        self.assertEqual(len(lines), 2, result.stderr)
        self.assertIsNotNone(PASSED.fullmatch(lines[0]), lines[0])
        self.assertEqual(lines[1], 'ValueError: caught here')

    def test_an_uncaught_exception_whose_walk_result_is_lost_reports_its_line_alone(self):
        # (a negative control: a walk that no handler stops, whose result is lost, as on AArch64)
        self.tool('lli')
        result = self.run_program('uncaught', UNCAUGHT, 'here', preload=self.shim(), UW_RESULT='-428009248', UW_WALK='1')
        self.assertEqual((result.returncode, result.stdout, result.stderr), (1, 'before\n', 'ValueError: nothing catches here\n'))

    def test_an_lsda_the_personality_cannot_read_is_named(self):
        self.tool('lli')
        result = self.run_program('caught', CAUGHT, 'here', preload=self.shim(), UW_LSDA='1')
        self.assertEqual((result.returncode, result.stdout), (1, ''), result.stderr)
        lines = result.stderr.splitlines()
        self.assertEqual(len(lines), 2, result.stderr)
        failed = FAILED.fullmatch(lines[0])
        self.assertIsNotNone(failed, lines[0])
        # libgcc calls the stop function and then the personality routine for each frame: the walk
        # gave up at the last frame it passed
        self.assertEqual(failed['bad'], failed['last'], lines[0])
        if not LOST:
            self.assertIsNone(failed['returned'], lines[0])
        self.assertEqual(lines[1], 'ValueError: caught here')

    def test_handlers_that_raise_again_leave_an_uncaught_exception_its_line(self):
        # (a negative control: each raise past an except that does not match it, and a finally,
        # ends at the stack's end, where the second walk finds no pad)
        self.tool('lli')
        result = self.run_program('passed_by', PASSED_BY, 'here')
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         (1, 'finally\n', 'ValueError: inner here\n'))


if __name__ == '__main__':
    unittest.main()
