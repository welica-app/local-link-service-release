"""Add your service checks here. Each test starts with a fresh database."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from test_smoke import FIXTURE, parallel_redirects, request, running_server, saved_rows, simulate_interrupted_write


class LinkServiceTest(unittest.TestCase):
    def setUp(self):
        self.folder = self.enterContext(TemporaryDirectory())
        self.database = Path(self.folder) / "exercise.sqlite"
        self.port = self.enterContext(running_server(self.database, FIXTURE["fixedMinutes"][0]))

    # Create and duplicate check.
    # Accepted, unknown and invalid redirect checks.
    # Stats freshness check against the reply and a separate saved-row read.
    # Per-client limit across codes. Another client has its own allowance.
    # Interrupted write with the supplied hook.
    # Two normal requests with the supplied parallel helper.
