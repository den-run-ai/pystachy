/* A writable file's buffers are malloc'd outside the heap (setbuf1): they count as heap bytes,
   so that files dropped without close() start collections (#100), and whatever closes a file
   takes back exactly what was counted; a standard stream's are never counted. Deterministic
   byte and collection counts, no RSS or timing thresholds. Like listprobe, this includes the
   real runtime and links runtime.py's IR; malloc and free are wrapped to see the buffers
   themselves (runtime.c mallocs nothing else). Last, tempfile's files are those of the descriptor of
   their exclusive open (pys_open_fd, pys_bopen_fd), which a symbolic link put at the name does not
   redirect; mkstemp()'s open (pys_open_excl) never takes the name of a file that exists, nor follows
   a link, and makes a file of mode 0600; and pys_urandom reads 256 bytes at a time.
   usage: make fileprobe (build/fileprobe [--lib]: started as pystachy ext starts a module) */
#define _GNU_SOURCE
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/random.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>
static int entropy = -1;                /* -1: getentropy()'s bytes; else the byte that the runtime's next call gives */
static int probe_getentropy(void *b, size_t n);
#define getentropy probe_getentropy
static void *buf_malloc(size_t n);
static void buf_free(void *p);
#define PYSTACHY_PROFILE_DATA
#define malloc(n) buf_malloc(n)
#define free(p) buf_free(p)
#include "../runtime.c"
#undef getentropy
#undef malloc
#undef free
#undef memcpy
#undef memmove

I pys_obj_eq(I c, I a, I b) { (void)c; return a == b; }
I pys_obj_cmp(I c, I op, I a, I b) { (void)c; (void)op; return a < b ? -1 : a > b; }
Str *pys_obj_repr(I c, I a, I b) { (void)c; (void)a; (void)b; return cstr("<object>"); }

static _Noreturn void bad(const char *what) { fprintf(stderr, "fileprobe: %s\n", what); exit(1); }
static int probe_getentropy(void *b, size_t n) {
  if (entropy < 0) return getentropy(b, n);
  memset(b, entropy++, n);
  return 0;
}
#define NB 1024
static void *bp[NB];                   /* the buffers malloc'd and not freed, their sizes; their bytes, at most */
static I bn[NB], nb, out, peak, nomem, was[3];
static void *buf_malloc(size_t n) {
  void *p = nomem ? 0 : malloc(n);
  if (p) {
    if (nb == NB) bad("more buffers than the probe counts");
    bp[nb] = p; bn[nb++] = (I)n;
    if ((out += (I)n) > peak) peak = out;
  }
  return p;
}
static void buf_free(void *p) {
  for (I i = 0; p && i < nb; i++)
    if (bp[i] == p) { out -= bn[i]; bp[i] = bp[--nb]; bn[i] = bn[nb]; break; }
  free(p);
}

static Str *dir;                       /* the collector's roots: the temporary directory, the file the */
static File *cur;                      /* program holds, and the files it keeps in a list */
static List *held;
static I *roots[] = {(I *)&dir, (I *)&cur, (I *)&held};
static File fake;                      /* a standard stream's stand-in */
static Str *name(I i) { char b[32]; snprintf(b, sizeof b, "/%lld", (long long)i); return pys_str_add(dir, cstr(b)); }
static I ext(void) { return out - (std_out.pb ? 8192 + std_out.bs : 0); }   /* the files' buffers: sys.stdout's aside */
__attribute__((noinline)) static void scrub(int gc) {   /* erase conservative roots in dead frames; then collect */
  volatile I pad[4096];
  for (I i = 0; i < 4096; i++) pad[i] = 0;
  if (gc) collect();
  if (pad[0]) bad("scrub");
}
static void live(const char *what) {   /* after a collection, the live bytes are the open files' buffers and a little */
  scrub(1);
  if (gc_live < ext() || gc_live >= ext() + 1048576) bad(what);
}
static void exits(const char *what) {  /* the files still open are closed as at exit: exactly their buffers go */
  I h = gc_heap, o = out;
  pys_files_exit();
  if (ext() || h - gc_heap != o - out) bad(what);
}
__attribute__((noinline)) static void churn(I n, I first) {   /* the issue's program: file i buffers i * 16 KiB, */
  for (I i = 1; i <= n; i++) {                                /* gets a line, and is dropped without close() */
    cur = pys_open(name(first + i), cstr("w"), 0, 0, i * 16384);
    pys_file_write(cur, cstr("x"));
  }
}
__attribute__((noinline)) static void hold(void) {   /* four files the program keeps, of 4 MiB buffers */
  for (I i = 0; i < 4; i++) pys_list_append(held, (I)pys_open(name(1010 + i), cstr("w"), 0, 0, 1 << 22));
}
__attribute__((noinline)) static void unhold(void) { held->a[1] = held->a[3] = 0; }
__attribute__((noinline)) static void wdrop(void) {  /* a writer dropped with its text pending */
  pys_file_write(pys_open(name(1020), cstr("w"), 0, 0, 1 << 22), cstr("first"));
}
__attribute__((noinline)) static void fill(void) {   /* 16 files dropped in turn, more than the descriptors left */
  for (I i = 0; i < 16; i++) { cur = pys_open(name(1030 + i), cstr("w"), 0, 0, 1 << 20); pys_file_write(cur, cstr("y")); }
}
static void unchanged(void) { _exit(gc_allocd == was[0] && gc_heap == was[1] && gc_live == was[2] ? 3 : 4); }
static void tidy(void) {               /* at exit, a failed check's too: the temporary files go */
  char b[4200];
  for (I i = 0; i <= 3000; i++) { snprintf(b, sizeof b, "%s/%lld", dir->s, (long long)i); unlink(b); }
  rmdir(dir->s);
}
/* With a three-byte limit, the OS takes "abc". The suffix "def" fits in
   the buffer, whether the short write happened in write() or in flush().
   Keep the limit through close, or lift it and check the exact bytes. */
static void buffered_write_count(struct rlimit saved, struct rlimit low) {
  for (int i = 0; i < 3; i++) {
    cur = pys_bopen(name(2997), cstr(i == 0 ? "wb" : "w+b"), 0, 0, 0, i == 2 ? 7 : 4);
    Str *data = cstr("abcdef");
    if (setrlimit(RLIMIT_FSIZE, &low)) bad("set buffered-write file-size limit");
    I written = pys_bfile_write(cur, data);
    struct stat st;
    if (written != 6 || fstat(fileno(cur->f), &st) || st.st_size != (i == 2 ? 0 : 3))
      bad("buffered write failed or reached the file too soon");
    if (flush1(cur) != EFBIG || flush1(cur) != EFBIG || pys_file_closed(cur) || pys_bfile_tell(cur) != 6 ||
        fstat(fileno(cur->f), &st) || st.st_size != 3)
      bad("failed flush lost pending bytes or changed the logical position");
    if (!i && (shut(cur) != EFBIG || !pys_file_closed(cur))) bad("close did not retry the failed flush");
    if (setrlimit(RLIMIT_FSIZE, &saved)) bad("restore buffered-write file-size limit");
    if (i) {
      if (i == 1) { pys_file_flush(cur); pys_file_flush(cur); }
      pys_file_close(cur);
      File *reader = pys_bopen(name(2997), cstr("rb"), 0, 0, 0, -1);
      Str *got = pys_bfile_read(reader, -1);
      if (got->len != 6 || memcmp(got->s, "abcdef", 6)) bad("retry lost or repeated bytes");
      pys_file_close(reader);
    }
    pys_file_close(cur);               /* repeated close succeeds even after a failed close */
    cur = 0;
  }
}

static void write_counts(void) {
  struct rlimit saved, low;
  if (getrlimit(RLIMIT_FSIZE, &saved) || saved.rlim_cur < 8 || saved.rlim_max < 8)
    bad("file-size limit cannot accommodate the write probes");
  struct sigaction ignored = {0}, old;
  ignored.sa_handler = SIG_IGN;
  if (sigemptyset(&ignored.sa_mask) || sigaction(SIGXFSZ, &ignored, &old)) bad("ignore SIGXFSZ");
  low = saved; low.rlim_cur = 3;       /* lower only the soft limit, so the original always remains restorable */
  buffered_write_count(saved, low);

  /* FileIO.write makes one OS write and reports a short write's progress. */
  cur = pys_bopen(name(2999), cstr("w+b"), 0, 0, 0, 0);
  Str *data = cstr("abcdefgh");
  if (setrlimit(RLIMIT_FSIZE, &low)) {
    if (sigaction(SIGXFSZ, &old, 0)) bad("restore SIGXFSZ after setrlimit failure");
    bad("set raw-write file-size limit");
  }
  I written = pys_bfile_write(cur, data);   /* write accepts three bytes; retrying the rest wrongly raises EFBIG */
  int limit_error = setrlimit(RLIMIT_FSIZE, &saved), signal_error = sigaction(SIGXFSZ, &old, 0);
  if (limit_error || signal_error) bad("restore raw-write process state");
  struct stat st;
  if (written != 3 || pys_bfile_tell(cur) != 3 || fstat(fileno(cur->f), &st) || st.st_size != 3)
    bad("raw write does not report the OS's short write and position");
  pys_bfile_seek(cur, 0, SEEK_SET);
  Str *readback = pys_bfile_read(cur, -1);
  if (readback->len != 3 || memcmp(readback->s, "abc", 3)) bad("raw short write changed the accepted bytes");
  if (pys_bfile_write(cur, cstr("defgh")) != 5 || pys_bfile_tell(cur) != 8)
    bad("raw write cannot continue from the short write's position");
  pys_bfile_seek(cur, 0, SEEK_SET);
  readback = pys_bfile_read(cur, -1);
  if (readback->len != 8 || memcmp(readback->s, "abcdefgh", 8)) bad("raw write loses or repeats bytes after a short write");
  pys_file_close(cur); cur = 0;
}

/* A read that fits in one chunk needs only the result allocation. UTF-8 validation
   counts its characters before CRLF translation. A bounded prefix, however, may
   leave an already validated part that the next check's count does not include. */
static void read_all_counts(void) {
  Str *path = name(2998);
  FILE *w = fopen(path->s, "wb");
  if (!w) bad("open read-all fixture");
  const char row[] = "x\303\251\342\202\254\360\237\230\200\r\n\r\0";
  for (I i = 0; i < 1024; i++)
    if (fwrite(row, 1, sizeof row - 1, w) != sizeof row - 1) bad("write read-all fixture");
  if (fclose(w)) bad("close read-all fixture");
  for (int keep = 0; keep <= 1; keep++) {
    for (int prefix = 0; prefix <= 1; prefix++) {
      cur = pys_open(path, cstr("r"), 0, keep ? cstr("") : 0, -1);
      if (prefix && pys_file_read(cur, 1)->len != 1) bad("read-all prefix");
      uint64_t before = profile_alloc_calls;
      Str *s = pys_file_read(cur, -1);
      if (profile_alloc_calls - before != 1) bad("read-all allocated a temporary buffer");
      I chars = 1024 * (7 + keep) - prefix;
      if (!prefix && s->chars1 != chars + 1) bad("read-all discarded the UTF-8 count");
      if (s->len != 1024 * (13 + keep) - prefix || pys_text_len(s) != chars)
        bad("wrong read-all byte or character count");
      pys_file_close(cur); cur = 0;
    }
  }
}

int main(int argc, char **argv) {
  if (argc > 1 && !strcmp(argv[1], "--lib")) { pys_enter(__builtin_frame_address(0)); pys_init_lib(roots, 3); }
  else pys_init(argc, argv, __builtin_frame_address(0), roots, 3);
  dir = pys_mkdtemp(); held = pys_list_new(4);
  atexit(tidy);

  /* 1. the issue's program: 128 files dropped with 136 MB of buffers in all run collections, which
     close them, their lines written, and the buffers outstanding stay within the collection limit */
  I n0 = gc_n, std = out - ext(), big = 8192 + 128 * 16384, opened = 0, written = 0;
  peak = out;
  churn(128, 0);
  I runs = gc_n - n0, most = peak - std;
  if (!runs) bad("files dropped with 136 MB of buffers run no collection");
  if (most > GC_MIN + 4 * big) bad("dropped files' buffers pile up past the collection limit");
  for (I i = 0; i < nfiles; i++) opened += !files[i]->closed;
  for (I i = 1; i <= 128; i++) { struct stat st; written += !stat(name(i)->s, &st) && st.st_size == 1; }
  if (!written || written + opened != 128) bad("a file the collector closed lost its line");
  exits("the exit's closes take back other than the files' buffers");

  /* 2. setbuf1 counts exactly a file's buffers, as handed out and in the heap, close() and the
     compiler's drop take back exactly them, and a standard stream's are never counted */
  I h = gc_heap, a = gc_allocd, o = out;
  fake.f = tmpfile(); fake.wr = fake.std = 1;
  if (!fake.f) bad("tmpfile");
  setbuf1(&fake, 1 << 20);
  if (gc_allocd != a || gc_heap != h || out - o != 8192 + (1 << 20)) bad("a standard stream's buffers are counted");
  shut(&fake);                         /* (its buffers stay, as sys.stdout's) */
  if (gc_heap != h || out - o != 8192 + (1 << 20)) bad("a standard stream's close takes back what was not counted");
  fclose(fake.f); buf_free(fake.pb);
  h = gc_heap; o = out;
  pys_file_close(&std_out);
  if (gc_heap != h || out != o) bad("sys.stdout.close() takes back what was not counted");
  scrub(1);
  File *f = pys_alloc(sizeof(File));
  f->f = fopen(name(1000)->s, "w"); f->wr = 1;
  if (!f->f) bad("fopen");
  a = gc_allocd; h = gc_heap;
  setbuf1(f, 12345);
  if (gc_allocd - a != 8192 + 12345 || gc_heap - h != 8192 + 12345) bad("setbuf1 counts other than a file's buffers");
  h = gc_heap;
  shut(f);
  if (h - gc_heap != 8192 + 12345) bad("shut takes back other than what setbuf1 counted");
  for (int how = 0; how < 2; how++) {
    scrub(1);
    f = pys_open(name(1001 + how), cstr("w"), 0, 0, 1 << 20);
    if (gc_allocd < 8192 + (1 << 20)) bad("open() hands out a file's buffers uncounted");
    h = gc_heap; o = out;
    if (how) pys_file_drop(f); else pys_file_close(f);
    if (h - gc_heap != o - out || o - out != 8192 + (1 << 20)) bad("a close takes back other than the file's buffers");
  }

  /* 3. after a collection, the open files' buffers are live bytes, and a dropped file's leave with it */
  hold();
  live("the open files' buffers are not live bytes");
  o = out;
  unhold();
  live("a dropped file's buffers stay live once the collector closes it");
  if (o - out != 2 * (8192 + (1 << 22))) bad("the collector closes no dropped file");
  exits("the exit's closes take back other than the kept files' buffers");

  /* 4. a dropped writer is closed before its file opens again, and when the descriptors run out */
  wdrop();
  scrub(0);
  o = out;
  f = pys_open(name(1020), cstr("r"), 0, 0, -1);
  Str *t = pys_file_read(f, -1);
  if (t->len != 5 || memcmp(t->s, "first", 5) || o - out != 8192 + (1 << 22))
    bad("a dropped writer is not closed before its file opens again");
  pys_file_close(f);
  struct rlimit rl, low;
  int fd = open("/dev/null", O_RDONLY);
  if (fd < 0 || close(fd) || getrlimit(RLIMIT_NOFILE, &rl)) bad("descriptors");
  low = rl; low.rlim_cur = fd + 10;
  scrub(1); n0 = gc_n;
  if (setrlimit(RLIMIT_NOFILE, &low)) bad("setrlimit");
  fill();
  if (setrlimit(RLIMIT_NOFILE, &rl)) bad("setrlimit");
  if (gc_n == n0) bad("running out of descriptors runs no collection");
  live("files closed when the descriptors ran out stay live");
  exits("the exit's closes take back other than the files' buffers");

  /* 5. PYSTACHY_GC=off: dropped files run no collection, and the exit takes back all their buffers */
  I stress = gc_stress;
  scrub(1); n0 = gc_n; o = out; gc_off = 1; gc_stress = 0;
  churn(64, 2000);
  if (gc_n != n0 || out - o != 8192 * 64 * 66) bad("PYSTACHY_GC=off collects");
  exits("PYSTACHY_GC=off: the exit's closes take back other than the files' buffers");
  gc_off = 0; gc_stress = stress;

  /* 6. buffered and raw write progress, then the allocations and character counts of text reads */
  write_counts();
  read_all_counts();

  /* 7. a buffer that cannot be allocated changes no counter (oom() ends the program, as always) */
  fflush(stdout);
  pid_t p = fork();
  if (!p) {
    scrub(1);
    f = pys_alloc(sizeof(File));
    f->f = fopen(name(3000)->s, "w"); f->wr = 1;
    if (!f->f || !freopen("/dev/null", "w", stderr)) _exit(5);   /* (oom()'s MemoryError) */
    was[0] = gc_allocd; was[1] = gc_heap; was[2] = gc_live; nomem = 1;
    atexit(unchanged);
    setbuf1(f, 1 << 20);
    _exit(6);
  }
  int st;
  if (p < 0 || waitpid(p, &st, 0) != p || !WIFEXITED(st) || WEXITSTATUS(st) != 3)
    bad("a buffer that cannot be allocated changes the counters");
  /* 8. tempfile's files (pys_open_fd, pys_bopen_fd): the File of the descriptor of the exclusive open,
     whatever is at the name by then. A symbolic link to another file put at the name between the two
     (as another process can in a shared directory) redirects nothing: the bytes written reach the file
     the exclusive open made, and the other file keeps its own; the control, an open by the name
     (pys_open), follows the link, so the check sees the redirection. The checks before an open
     (pys_open_check, pys_bopen_check) make no file */
  char made[4200], kept[4200], moved[4200]; struct stat ts, was;
  snprintf(kept, sizeof kept, "%s/other.x", dir->s);
  snprintf(moved, sizeof moved, "%s/link.x", dir->s);
  for (int how = 0; how < 3; how++) {  /* pys_open_fd, pys_bopen_fd, and the control */
    FILE *k = fopen(kept, "w");
    if (!k || fputs("keep", k) < 0 || fclose(k)) bad("cannot make the file that the link names");
    snprintf(made, sizeof made, "%s/fd%d.x", dir->s, how);
    I fd = pys_open_excl(cstr(made));
    if (fd < 0 || fstat((int)fd, &was)) bad("pys_open_excl made no file");
    if (symlink(kept, moved) || rename(moved, made)) bad("cannot put a symbolic link at the file's name");
    File *o = how == 0 ? pys_open_fd(fd, cstr(made), cstr("w"), 0, 0, -1)
            : how == 1 ? pys_bopen_fd(fd, cstr(made), cstr("wb"), 0, 0, 0, -1)
            : (close((int)fd), pys_open(cstr(made), cstr("w"), 0, 0, -1));
    if (how < 2 && fileno(o->f) != (int)fd) bad("a descriptor's File holds another descriptor");
    if ((how == 1 ? pys_bfile_write(o, cstr("written")) : pys_file_write(o, cstr("written"))) != 7) bad("the File did not write");
    if (flush1(o)) bad("the File did not flush");
    int redirected = stat(kept, &ts) || ts.st_size != 4;
    if (how < 2 && (redirected || fstat(fileno(o->f), &ts) || ts.st_dev != was.st_dev || ts.st_ino != was.st_ino || ts.st_size != 7))
      bad("a descriptor's File wrote through the symbolic link put at its name");
    if (how == 2 && !redirected) bad("an open by the name did not follow the link: this check cannot see a redirection");
    pys_file_close(o);
    unlink(made); unlink(kept);
  }
  snprintf(made, sizeof made, "%s/checked.x", dir->s);
  pys_open_check(cstr(made), cstr("w+"), 0, 0, -1);
  pys_bopen_check(cstr(made), cstr("x+b"), 0, 0, 0, -1);
  if (!lstat(made, &ts)) bad("a check before an open made the file");
  /* 9. mkstemp()'s open (pys_open_excl): -1 for a name that exists, whose bytes it keeps, also for a
     symbolic link, which it does not follow; else a new, empty file of mode 0600, open for writing,
     whose descriptor is closed on exec. And os.urandom() (pys_urandom): getentropy()'s bytes, 256 at
     a time (two scripted calls give 300), and none for 0 */
  snprintf(kept, sizeof kept, "%s/excl.x", dir->s);
  FILE *k = fopen(kept, "w");
  if (!k || fputs("keep", k) < 0 || fclose(k)) bad("cannot make the file whose name pys_open_excl must not take");
  if (pys_open_excl(cstr(kept)) != -1 || stat(kept, &ts) || ts.st_size != 4) bad("pys_open_excl opened a file that exists");
  snprintf(made, sizeof made, "%s/excl.link", dir->s);
  char target[4200]; snprintf(target, sizeof target, "%s/excl.target", dir->s);
  if (symlink(target, made)) bad("cannot make the symbolic link that pys_open_excl must not follow");
  if (pys_open_excl(cstr(made)) != -1 || !lstat(target, &ts)) bad("pys_open_excl followed a symbolic link");
  unlink(made);
  snprintf(made, sizeof made, "%s/excl.y", dir->s);
  I efd = pys_open_excl(cstr(made));
  if (efd < 0 || stat(made, &ts) || (ts.st_mode & 0777) != 0600 || ts.st_size || !(fcntl((int)efd, F_GETFD) & FD_CLOEXEC))
    bad("pys_open_excl's file is not new, empty, of mode 0600 and closed on exec");
  if (write((int)efd, "ab", 2) != 2 || close((int)efd) || stat(made, &ts) || ts.st_size != 2) bad("pys_open_excl's descriptor does not write the file");
  unlink(kept); unlink(made);
  entropy = 7;
  Str *u = pys_urandom(300);
  entropy = -1;
  if (u->len != 300) bad("pys_urandom gave another count of bytes");
  for (I i = 0; i < 300; i++) if ((unsigned char)u->s[i] != (i < 256 ? 7 : 8)) bad("pys_urandom read other than 256 bytes at a time");
  if (pys_urandom(0)->len != 0) bad("pys_urandom gave bytes for a count of 0");
  printf("fileprobe: 128 files dropped with 136314880 bytes of buffers ran %lld collections, %lld bytes at most outstanding"
         " (limit %lld); opens, closes, collections and the exit balance; standard streams aside\n",
         (long long)runs, (long long)most, (long long)(GC_MIN + 4 * big));
  return 0;
}
