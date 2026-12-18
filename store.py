"""Store for the local link exercise. Each operation opens its own connection."""

from contextlib import closing, contextmanager
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS links (
    code TEXT PRIMARY KEY,
    target TEXT NOT NULL,
    redirects INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS events (
    client TEXT NOT NULL,
    minute INTEGER NOT NULL,
    code TEXT NOT NULL
);
"""


class DuplicateCode(Exception):
    pass


class UnknownCode(Exception):
    pass


class MinuteLimit(Exception):
    pass


class SimulatedWriteFailure(Exception):
    pass


class Store:
    def __init__(self, database):
        self.database = database
        self._stats_cache = {}
        with closing(self._connect()) as conn:
            conn.executescript(SCHEMA)

    def _connect(self):
        return sqlite3.connect(self.database, timeout=5, isolation_level=None)

    @contextmanager
    def _write(self):
        with closing(self._connect()) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                yield conn
            except BaseException:
                conn.rollback()
                raise
            else:
                conn.commit()

    @staticmethod
    def _lookup(conn, code):
        """Return (target, redirects), or raise UnknownCode."""
        row = conn.execute(
            "SELECT target, redirects FROM links WHERE code = ?", (code,)
        ).fetchone()
        if row is None:
            raise UnknownCode(code)
        return row

    @staticmethod
    def _insert_link(conn, code, target):
        """Insert a new link. An existing code raises DuplicateCode."""
        try:
            conn.execute("INSERT INTO links (code, target) VALUES (?, ?)", (code, target))
        except sqlite3.IntegrityError as error:
            raise DuplicateCode(code) from error

    @staticmethod
    def _client_count(conn, client, minute):
        """Return the accepted redirects for this client and minute across all codes."""
        return conn.execute(
            "SELECT COUNT(*) FROM events WHERE client = ? AND minute = ?",
            (client, minute),
        ).fetchone()[0]

    @staticmethod
    def _save_redirect(conn, code, client, minute, *, simulate_failure=False):
        """Add one event and increase its link count, using the caller's transaction."""
        conn.execute(
            "INSERT INTO events (client, minute, code) VALUES (?, ?, ?)",
            (client, minute, code),
        )
        if simulate_failure:
            raise SimulatedWriteFailure("Stopped between the insert and the count update.")
        conn.execute("UPDATE links SET redirects = redirects + 1 WHERE code = ?", (code,))

    def create(self, code, target):
        """Store the new link with zero redirects. Return the code."""
        # TODO: use _write and _insert_link, then return the new code.
        raise NotImplementedError

    def resolve(self, code, client, minute):
        """Record one accepted redirect and return the saved target address."""
        # TODO: in one _write transaction, look up the target, check the client's
        # minute allowance, and save the accepted redirect. Return the target.
        raise NotImplementedError

    def stats(self, code):
        """Return the redirect count for this link, or raise UnknownCode."""
        if code not in self._stats_cache:
            with closing(self._connect()) as conn:
                _, redirects = self._lookup(conn, code)
            self._stats_cache[code] = redirects
        return self._stats_cache[code]
