"""Check the creation milestone in a fresh local database."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from test_smoke import FIXTURE, request, running_server, saved_rows


def main():
    with TemporaryDirectory() as home:
        database = Path(home) / "demo.sqlite"
        with running_server(database, FIXTURE["fixedMinutes"][0]) as port:
            link = FIXTURE["fixtureLinks"][0]
            health = request(port, "GET", "/health")
            created = request(port, "POST", "/links", data={"code": link["code"], "target": link["target"]})
            repeated = request(port, "POST", "/links",
                               data={"code": link["code"], "target": FIXTURE["duplicateTarget"]})
            saved = saved_rows(database)
        statuses = [health.status, created.status, repeated.status]
    print(json.dumps({"statuses": statuses, "saved": saved}, indent=2))
    assert statuses == [200, 201, 409]
    assert saved == {"links": {link["code"]: {"target": link["target"], "redirects": 0}}, "events": 0}


if __name__ == "__main__":
    main()
