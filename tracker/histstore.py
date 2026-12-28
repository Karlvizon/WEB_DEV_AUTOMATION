"""The one safe way to write history.json (2026-12-21).

Why: server.py and build_mlp_tracker.py each emptied the file and rewrote it. A second writer that read it in that moment
got nothing, took the history as empty and saved only its own line: on 2026-12-21 at 18:31 3,586 entries became 1.
Now: one writer at a time (lock file, also between processes), the whole file is swapped in at once (os.replace), and a
file that cannot be read is NEVER written over - the new line waits in history.pending.jsonl and goes in with the next save.
Rows are [when, dealer, mlp, what, status], newest first.
"""
import json
import os
import time
from contextlib import contextmanager
from pathlib import Path

HIST = Path(__file__).resolve().parent / "history.json"


class Unreadable(Exception):
    """history.json is there but cannot be read - do not write over it."""


def _retry(fn, secs=5.0):
    end = time.time() + secs
    while True:
        try:
            return fn()
        except (OSError, ValueError):
            if time.time() > end:
                raise
            time.sleep(0.05)


class Busy(Exception):
    """Another program holds .tracker.lock."""


@contextmanager
def tracker_lock(path, who, wait=120.0, stale=300.0, poll=1.0):
    """The .tracker.lock shared by the engine, web edits and restore (2026-12-28).
    Taken in one step (O_EXCL), so two programs can never both get it; only the holder removes it (its own token)."""
    lk, end = str(path), time.time() + wait
    token = f"{who} {os.getpid()} {time.time():.6f} {time.strftime('%Y-%m-%d %H:%M:%S')}"
    while True:
        try:
            fd = os.open(lk, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            try:
                os.write(fd, token.encode("utf-8"))
            finally:
                os.close(fd)
            break
        except OSError:                       # taken (or Windows is still deleting it)
            try:   # only the age is checked while waiting: reading it would block the holder's delete on Windows
                if time.time() - os.path.getmtime(lk) > stale:
                    old = Path(lk).read_text(encoding="utf-8", errors="replace")
                    time.sleep(0.05)
                    if time.time() - os.path.getmtime(lk) > stale and Path(lk).read_text(encoding="utf-8", errors="replace") == old:
                        os.unlink(lk)            # left behind by a stopped program
                        continue
            except OSError:
                pass
            if time.time() > end:
                raise Busy("another program is updating the tracker (.tracker.lock)")
            time.sleep(poll)
    try:
        yield
    finally:
        try:
            if Path(lk).read_text(encoding="utf-8", errors="replace") == token:
                _retry(lambda: os.unlink(lk), 5)
        except OSError:
            pass


@contextmanager
def lock(path=HIST, wait=20.0, stale=60.0):
    lk, end = str(path) + ".lock", time.time() + wait
    while True:
        try:
            os.close(os.open(lk, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except OSError:                       # taken (or Windows is still deleting it)
            try:
                if time.time() - os.path.getmtime(lk) > stale:   # left behind by a stopped program
                    os.unlink(lk)
                    continue
            except OSError:
                pass
            if time.time() > end:
                raise Unreadable("history.json is locked by another program")
            time.sleep(0.02)
    try:
        yield
    finally:
        try:
            _retry(lambda: os.unlink(lk), 2)
        except OSError:
            pass


def read(path=HIST):
    """All rows. [] only when the file does not exist; raises Unreadable when it stays unreadable."""
    path = Path(path)

    def go():
        if not path.exists():
            return []
        with open(path, encoding="utf-8") as f:
            rows = json.load(f)
        if not isinstance(rows, list):
            raise ValueError("not a list")
        return rows
    try:
        return _retry(go)
    except (OSError, ValueError) as e:
        raise Unreadable(str(e)) from e


def _write(rows, path):
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=0)
    _retry(lambda: os.replace(tmp, path))     # Windows refuses while somebody reads it: try again


def _pending(path):
    p, rows = Path(str(path) + "").with_name("history.pending.jsonl"), []
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            try:
                rows.insert(0, json.loads(line))
            except ValueError:
                pass
    return p, rows


def add(rows, path=HIST):
    """Put new rows (newest first) on top. Never raises: a row that cannot be saved now waits in history.pending.jsonl."""
    path = Path(path)
    try:
        with lock(path):
            p, waiting = _pending(path)
            _write(list(rows) + waiting + read(path), path)
            if waiting:
                p.unlink()
        return True
    except (Unreadable, OSError):
        with open(path.with_name("history.pending.jsonl"), "a", encoding="utf-8") as f:
            for r in reversed(list(rows)):
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        return False


def save(rows, loaded, path=HIST):
    """Save a full list that was made from `loaded` (the raw rows read earlier). Rows other programs added since then are kept."""
    path = Path(path)
    with lock(path):
        seen = {}
        for r in loaded:
            k = json.dumps(r, ensure_ascii=False)
            seen[k] = seen.get(k, 0) + 1
        extra = []
        for r in read(path):
            k = json.dumps(r, ensure_ascii=False)
            if seen.get(k):
                seen[k] -= 1
            else:
                extra.append(r)
        _write(extra + list(rows), path)
