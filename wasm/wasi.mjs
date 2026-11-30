// WASI preview 1 for hosts without Node (web.mjs): arguments, environment, clocks, random bytes,
// standard streams the host supplies, and a file system in memory. Its start(), initialize() and
// getImportObject() are node:wasi's. Calls it has no use for return ENOSYS; sockets, links and
// renames are unsupported.
const SUCCESS = 0, EBADF = 8, EEXIST = 20, EINVAL = 28, EISDIR = 31, ENOENT = 44, ENOSYS = 52, ENOTDIR = 54,
  ENOTEMPTY = 55, ENOTSUP = 58, ESPIPE = 70;
const CHARACTER_DEVICE = 2, DIRECTORY = 3, REGULAR_FILE = 4;
const O_CREAT = 1, O_DIRECTORY = 2, O_EXCL = 4, O_TRUNC = 8, FD_APPEND = 1;
const RIGHTS = 0x1fffffffn;
const encoder = new TextEncoder();
const decoder = new TextDecoder();

export class WasiExit extends Error {
  constructor(code) {
    super(`exit ${code}`);
    this.code = code;
  }
}

// A normalized absolute path ("/a/b") of path, relative to dir where it is not absolute; null
// where ".." leaves the root.
function resolve(dir, path) {
  const parts = [];
  for (const part of (path.startsWith("/") ? path : `${dir}/${path}`).split("/")) {
    if (part === "" || part === ".") continue;
    if (part === "..") {
      if (parts.length === 0) return null;
      parts.pop();
    } else {
      parts.push(part);
    }
  }
  return `/${parts.join("/")}`;
}

// options: args (with argv[0]) and env; files, a Map of absolute paths to Uint8Array contents,
// which the guest reads and may replace; stdin, the bytes fd 0 reads; stdout(bytes) and
// stderr(bytes), which receive what fds 1 and 2 write. The root directory is preopened as fd 3.
export class MemoryWasi {
  constructor({ args = [], env = {}, files = new Map(), stdin = new Uint8Array(0), stdout = () => {}, stderr = () => {} } = {}) {
    this.args = args.map((a) => encoder.encode(`${a}\0`));
    this.env = Object.entries(env).map(([k, v]) => encoder.encode(`${k}=${v}\0`));
    // Each file is a node ({data, ino}) that its descriptors hold, so unlinking or replacing its
    // name leaves them reading it; files, the host's view, maps each name to its node's bytes.
    this.files = files;
    this.nodes = new Map();
    this.inodes = 2;
    this.dirs = new Set(["/"]);
    this.dirIno = new Map();
    for (const [path, data] of files) {
      this.nodes.set(path, { data, ino: this.inodes++ });
      this.addParents(path);
    }
    this.fds = new Map([
      [0, { kind: "stdin", data: stdin, pos: 0 }],
      [1, { kind: "out", write: stdout }],
      [2, { kind: "out", write: stderr }],
      [3, { kind: "dir", path: "/", preopen: "/" }],
    ]);
    this.next = 4;
    this.memory = null;
    this.wasiImport = this.imports();
  }

  getImportObject() {
    return { wasi_snapshot_preview1: this.wasiImport };
  }

  // a command: its status, from _start returning (0) or proc_exit
  start(instance) {
    this.memory = instance.exports.memory;
    try {
      instance.exports._start();
      return 0;
    } catch (error) {
      if (error instanceof WasiExit) return error.code;
      throw error;
    }
  }

  // a reactor
  initialize(instance) {
    this.memory = instance.exports.memory;
    instance.exports._initialize?.();
  }

  addParents(path) {
    for (let at = path.lastIndexOf("/"); at > 0; at = path.lastIndexOf("/", at - 1)) this.dirs.add(path.slice(0, at));
  }

  // a new, empty file named path
  create(path) {
    const node = { data: new Uint8Array(0), ino: this.inodes++ };
    this.nodes.set(path, node);
    this.files.set(path, node.data);
    return node;
  }

  // node's bytes are now data: the host sees them under each name still linked to node
  store(node, data) {
    node.data = data;
    for (const [path, n] of this.nodes) if (n === node) this.files.set(path, data);
  }

  dirInode(path) {
    if (!this.dirIno.has(path)) this.dirIno.set(path, this.inodes++);
    return this.dirIno.get(path);
  }

  view() {
    return new DataView(this.memory.buffer);
  }

  bytes(pointer, length) {
    return new Uint8Array(this.memory.buffer, pointer >>> 0, length >>> 0);
  }

  string(pointer, length) {
    return decoder.decode(this.bytes(pointer, length));
  }

  // the absolute path that a path argument names under directory fd dirfd, or an errno
  path(dirfd, pointer, length) {
    const dir = this.fds.get(dirfd >>> 0);
    if (dir === undefined) return EBADF;
    if (dir.kind !== "dir") return ENOTDIR;
    return resolve(dir.path, this.string(pointer, length)) ?? ENOENT;
  }

  // write each of a list's byte strings and their pointers (args_get, environ_get)
  list(items, pointers, buffer) {
    const view = this.view();
    let at = buffer >>> 0;
    for (let i = 0; i < items.length; i++) {
      view.setUint32((pointers >>> 0) + 4 * i, at, true);
      this.bytes(at, items[i].length).set(items[i]);
      at += items[i].length;
    }
    return SUCCESS;
  }

  sizes(items, count, size) {
    const view = this.view();
    view.setUint32(count >>> 0, items.length, true);
    view.setUint32(size >>> 0, items.reduce((n, b) => n + b.length, 0), true);
    return SUCCESS;
  }

  filestat(pointer, type, size, ino = 0) {
    const view = this.view();
    for (let at = 0; at < 64; at += 8) view.setBigUint64((pointer >>> 0) + at, 0n, true);
    view.setBigUint64(pointer >>> 0, 1n, true); // (one device: inodes tell files apart, as samefile asks)
    view.setBigUint64((pointer >>> 0) + 8, BigInt(ino), true);
    view.setUint8((pointer >>> 0) + 16, type);
    view.setBigUint64((pointer >>> 0) + 24, 1n, true);
    view.setBigUint64((pointer >>> 0) + 32, BigInt(size), true);
    return SUCCESS;
  }

  // the bytes a file descriptor of a file reads, as an array that writes may grow
  contents(entry) {
    return entry.node.data;
  }

  imports() {
    const w = this;
    const nosys = () => ENOSYS;
    return {
      args_get: (argv, buffer) => w.list(w.args, argv, buffer),
      args_sizes_get: (count, size) => w.sizes(w.args, count, size),
      environ_get: (environ, buffer) => w.list(w.env, environ, buffer),
      environ_sizes_get: (count, size) => w.sizes(w.env, count, size),
      clock_res_get(id, resolution) {
        if ((id >>> 0) > 3) return EINVAL;
        w.view().setBigUint64(resolution >>> 0, 1000n, true);
        return SUCCESS;
      },
      clock_time_get(id, precision, time) {
        let ns;
        if ((id >>> 0) === 0) ns = BigInt(Date.now()) * 1000000n;
        else if ((id >>> 0) <= 3) ns = BigInt(Math.round(performance.now() * 1e6));
        else return EINVAL;
        w.view().setBigUint64(time >>> 0, ns, true);
        return SUCCESS;
      },
      random_get(buffer, length) {
        // getRandomValues fills at most 65,536 bytes a call
        for (let at = 0; at < (length >>> 0); at += 65536) {
          crypto.getRandomValues(w.bytes((buffer >>> 0) + at, Math.min(65536, (length >>> 0) - at)));
        }
        return SUCCESS;
      },
      proc_exit(code) {
        throw new WasiExit(code >>> 0);
      },
      sched_yield: () => SUCCESS,
      poll_oneoff(subscriptions, events, count, written) {
        // Clock subscriptions wait (time.sleep): with Atomics.wait where the host allows blocking,
        // as a Web Worker does, else by spinning. Descriptors are always ready.
        const view = w.view();
        let wait = 0, n = 0;
        for (let i = 0; i < (count >>> 0); i++) {
          const s = (subscriptions >>> 0) + 48 * i, e = (events >>> 0) + 32 * n;
          const tag = view.getUint8(s + 8);
          if (tag === 0) {
            const timeout = Number(view.getBigUint64(s + 24, true)) / 1e6;
            const absolute = (view.getUint16(s + 40, true) & 1) !== 0;
            wait = Math.max(wait, absolute ? timeout - Date.now() : timeout);
          }
          view.setBigUint64(e, view.getBigUint64(s, true), true);
          view.setUint16(e + 8, SUCCESS, true);
          view.setUint8(e + 10, tag);
          view.setBigUint64(e + 16, 0n, true);
          view.setUint16(e + 24, 0, true);
          n++;
        }
        if (wait > 0) {
          try {
            Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, wait);
          } catch {
            for (const end = performance.now() + wait; performance.now() < end;);
          }
        }
        view.setUint32(written >>> 0, n, true);
        return SUCCESS;
      },
      fd_prestat_get(fd, pointer) {
        const entry = w.fds.get(fd >>> 0);
        if (entry?.preopen === undefined) return EBADF;
        w.view().setUint8(pointer >>> 0, 0);
        w.view().setUint32((pointer >>> 0) + 4, encoder.encode(entry.preopen).length, true);
        return SUCCESS;
      },
      fd_prestat_dir_name(fd, pointer, length) {
        const entry = w.fds.get(fd >>> 0);
        if (entry?.preopen === undefined) return EBADF;
        const name = encoder.encode(entry.preopen);
        if ((length >>> 0) < name.length) return EINVAL;
        w.bytes(pointer, name.length).set(name);
        return SUCCESS;
      },
      fd_fdstat_get(fd, pointer) {
        const entry = w.fds.get(fd >>> 0);
        if (entry === undefined) return EBADF;
        const view = w.view();
        const type = entry.kind === "dir" ? DIRECTORY : entry.kind === "file" ? REGULAR_FILE : CHARACTER_DEVICE;
        view.setUint8(pointer >>> 0, type);
        view.setUint16((pointer >>> 0) + 2, entry.append ? FD_APPEND : 0, true);
        view.setBigUint64((pointer >>> 0) + 8, RIGHTS, true);
        view.setBigUint64((pointer >>> 0) + 16, RIGHTS, true);
        return SUCCESS;
      },
      fd_fdstat_set_flags: (fd) => (w.fds.has(fd >>> 0) ? SUCCESS : EBADF),
      fd_filestat_get(fd, pointer) {
        const entry = w.fds.get(fd >>> 0);
        if (entry === undefined) return EBADF;
        if (entry.kind === "dir") return w.filestat(pointer, DIRECTORY, 0, w.dirInode(entry.path));
        if (entry.kind === "file") return w.filestat(pointer, REGULAR_FILE, entry.node.data.length, entry.node.ino);
        return w.filestat(pointer, CHARACTER_DEVICE, 0);
      },
      path_filestat_get(dirfd, flags, pointer, length, stat) {
        const path = w.path(dirfd, pointer, length);
        if (typeof path === "number") return path;
        const node = w.nodes.get(path);
        if (node !== undefined) return w.filestat(stat, REGULAR_FILE, node.data.length, node.ino);
        if (w.dirs.has(path)) return w.filestat(stat, DIRECTORY, 0, w.dirInode(path));
        return ENOENT;
      },
      path_open(dirfd, dirflags, pointer, length, oflags, base, inheriting, fdflags, opened) {
        const path = w.path(dirfd, pointer, length);
        if (typeof path === "number") return path;
        let entry;
        if (w.dirs.has(path)) {
          if (oflags & (O_CREAT | O_TRUNC)) return EISDIR;
          entry = { kind: "dir", path };
        } else {
          if (oflags & O_DIRECTORY) return w.nodes.has(path) ? ENOTDIR : ENOENT;
          let node = w.nodes.get(path);
          if (node !== undefined) {
            if ((oflags & O_CREAT) && (oflags & O_EXCL)) return EEXIST;
            if (oflags & O_TRUNC) w.store(node, new Uint8Array(0));
          } else {
            if (!(oflags & O_CREAT)) return ENOENT;
            if (!w.dirs.has(path.slice(0, path.lastIndexOf("/")) || "/")) return ENOENT;
            node = w.create(path);
          }
          entry = { kind: "file", path, node, pos: 0, append: (fdflags & FD_APPEND) !== 0 };
        }
        const fd = w.next++;
        w.fds.set(fd, entry);
        w.view().setUint32(opened >>> 0, fd, true);
        return SUCCESS;
      },
      path_create_directory(dirfd, pointer, length) {
        const path = w.path(dirfd, pointer, length);
        if (typeof path === "number") return path;
        if (w.dirs.has(path) || w.nodes.has(path)) return EEXIST;
        if (!w.dirs.has(path.slice(0, path.lastIndexOf("/")) || "/")) return ENOENT;
        w.dirs.add(path);
        return SUCCESS;
      },
      path_unlink_file(dirfd, pointer, length) {
        const path = w.path(dirfd, pointer, length);
        if (typeof path === "number") return path;
        if (w.dirs.has(path)) return EISDIR;
        // (the name goes; a descriptor that holds the file still reads and writes it)
        if (!w.nodes.delete(path)) return ENOENT;
        w.files.delete(path);
        return SUCCESS;
      },
      path_remove_directory(dirfd, pointer, length) {
        const path = w.path(dirfd, pointer, length);
        if (typeof path === "number") return path;
        if (!w.dirs.has(path)) return w.nodes.has(path) ? ENOTDIR : ENOENT;
        const prefix = `${path}/`;
        if ([...w.nodes.keys(), ...w.dirs].some((p) => p.startsWith(prefix))) return ENOTEMPTY;
        w.dirs.delete(path);
        return SUCCESS;
      },
      path_readlink: () => EINVAL,
      fd_close(fd) {
        const entry = w.fds.get(fd >>> 0);
        if (entry === undefined || (fd >>> 0) < 3 || entry.preopen !== undefined) return entry === undefined ? EBADF : ENOTSUP;
        w.fds.delete(fd >>> 0);
        return SUCCESS;
      },
      fd_read(fd, iovs, count, read) {
        const entry = w.fds.get(fd >>> 0);
        if (entry === undefined) return EBADF;
        if (entry.kind === "dir") return EISDIR;
        if (entry.kind === "out") return EBADF;
        const data = entry.kind === "stdin" ? entry.data : w.contents(entry);
        const view = w.view();
        let total = 0;
        for (let i = 0; i < (count >>> 0); i++) {
          const buffer = view.getUint32((iovs >>> 0) + 8 * i, true), length = view.getUint32((iovs >>> 0) + 8 * i + 4, true);
          const chunk = data.subarray(entry.pos, entry.pos + length);
          w.bytes(buffer, chunk.length).set(chunk);
          entry.pos += chunk.length;
          total += chunk.length;
          if (chunk.length < length) break;
        }
        view.setUint32(read >>> 0, total, true);
        return SUCCESS;
      },
      fd_pread(fd, iovs, count, offset, read) {
        const entry = w.fds.get(fd >>> 0);
        if (entry?.kind !== "file") return entry === undefined ? EBADF : ESPIPE;
        const pos = entry.pos;
        entry.pos = Number(offset);
        const status = w.wasiImport.fd_read(fd, iovs, count, read);
        entry.pos = pos;
        return status;
      },
      fd_write(fd, iovs, count, written) {
        const entry = w.fds.get(fd >>> 0);
        if (entry === undefined) return EBADF;
        if (entry.kind === "dir") return EISDIR;
        if (entry.kind === "stdin") return EBADF;
        const view = w.view();
        const chunks = [];
        let total = 0;
        for (let i = 0; i < (count >>> 0); i++) {
          const buffer = view.getUint32((iovs >>> 0) + 8 * i, true), length = view.getUint32((iovs >>> 0) + 8 * i + 4, true);
          chunks.push(w.bytes(buffer, length).slice());
          total += length;
        }
        if (entry.kind === "out") {
          for (const chunk of chunks) if (chunk.length > 0) entry.write(chunk);
        } else {
          let data = w.contents(entry);
          if (entry.append) entry.pos = data.length;
          if (entry.pos + total > data.length) {
            const grown = new Uint8Array(entry.pos + total);
            grown.set(data);
            data = grown;
            w.store(entry.node, data);
          }
          for (const chunk of chunks) {
            data.set(chunk, entry.pos);
            entry.pos += chunk.length;
          }
        }
        view.setUint32(written >>> 0, total, true);
        return SUCCESS;
      },
      fd_seek(fd, offset, whence, position) {
        const entry = w.fds.get(fd >>> 0);
        if (entry === undefined) return EBADF;
        if (entry.kind !== "file" && entry.kind !== "stdin") return ESPIPE;
        const size = entry.kind === "stdin" ? entry.data.length : w.contents(entry).length;
        const base = whence === 0 ? 0 : whence === 1 ? entry.pos : whence === 2 ? size : NaN;
        const pos = base + Number(offset);
        if (!(pos >= 0)) return EINVAL;
        entry.pos = pos;
        w.view().setBigUint64(position >>> 0, BigInt(pos), true);
        return SUCCESS;
      },
      fd_tell(fd, position) {
        const entry = w.fds.get(fd >>> 0);
        if (entry === undefined) return EBADF;
        if (entry.kind !== "file" && entry.kind !== "stdin") return ESPIPE;
        w.view().setBigUint64(position >>> 0, BigInt(entry.pos), true);
        return SUCCESS;
      },
      fd_readdir(fd, buffer, length, cookie, used) {
        const entry = w.fds.get(fd >>> 0);
        if (entry === undefined) return EBADF;
        if (entry.kind !== "dir") return ENOTDIR;
        const prefix = entry.path === "/" ? "/" : `${entry.path}/`;
        const names = new Map();
        for (const p of w.nodes.keys()) if (p.startsWith(prefix) && !p.slice(prefix.length).includes("/")) names.set(p.slice(prefix.length), REGULAR_FILE);
        for (const p of w.dirs) if (p !== entry.path && p.startsWith(prefix) && !p.slice(prefix.length).includes("/")) names.set(p.slice(prefix.length), DIRECTORY);
        const sorted = [...names].sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0));
        const view = w.view();
        let at = 0;
        for (let i = Number(cookie); i < sorted.length && at < (length >>> 0); i++) {
          const name = encoder.encode(sorted[i][0]);
          const record = new Uint8Array(24 + name.length);
          const rv = new DataView(record.buffer);
          rv.setBigUint64(0, BigInt(i + 1), true);
          rv.setBigUint64(8, BigInt(i + 1), true);
          rv.setUint32(16, name.length, true);
          rv.setUint8(20, sorted[i][1]);
          record.set(name, 24);
          const take = Math.min(record.length, (length >>> 0) - at);
          w.bytes((buffer >>> 0) + at, take).set(record.subarray(0, take));
          at += take;
        }
        view.setUint32(used >>> 0, at, true);
        return SUCCESS;
      },
      fd_advise: () => SUCCESS,
      fd_allocate: nosys,
      fd_datasync: (fd) => (w.fds.has(fd >>> 0) ? SUCCESS : EBADF),
      fd_sync: (fd) => (w.fds.has(fd >>> 0) ? SUCCESS : EBADF),
      fd_filestat_set_size(fd, size) {
        const entry = w.fds.get(fd >>> 0);
        if (entry?.kind !== "file") return entry === undefined ? EBADF : EINVAL;
        const data = new Uint8Array(Number(size));
        data.set(w.contents(entry).subarray(0, data.length));
        w.store(entry.node, data);
        return SUCCESS;
      },
      fd_filestat_set_times: () => SUCCESS,
      fd_fdstat_set_rights: () => SUCCESS,
      fd_pwrite: () => ENOTSUP,
      fd_renumber: () => ENOTSUP,
      path_filestat_set_times: () => SUCCESS,
      path_link: () => ENOTSUP,
      path_rename: () => ENOTSUP,
      path_symlink: () => ENOTSUP,
      sock_accept: () => ENOTSUP,
      sock_recv: () => ENOTSUP,
      sock_send: () => ENOTSUP,
      sock_shutdown: () => ENOTSUP,
    };
  }
}
