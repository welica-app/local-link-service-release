"""Check persistence by opening the same database in two local processes."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from test_smoke import FIXTURE, request, running_server, saved_rows


def project_counts(snapshot):
    return {code: values["redirects"] for code, values in snapshot["links"].items()}


def service_counts(port, codes):
    result = {}
    for code in codes:
        response = request(port, "GET", f"/stats/{code}")
        assert response.status == 200 and response.body["code"] == code, response
        result[code] = response.body["redirects"]
    return result


def walkthrough(database):
    links = FIXTURE["fixtureLinks"]
    codes = [link["code"] for link in links]
    sequence = FIXTURE["restart"]
    client = FIXTURE["clientLabels"][0]
    current_minute, next_minute = FIXTURE["fixedMinutes"]

    with running_server(database, current_minute) as port:
        for link in links:
            reply = request(port, "POST", "/links", data={"code": link["code"], "target": link["target"]})
            assert reply.status == 201, reply
        statuses = [
            request(port, "GET", f"/s/{code}", clients=(client,)).status
            for code in sequence["minute240SanaCodes"]
        ]
        before_stats = service_counts(port, codes)
        before_snapshot = saved_rows(database)
    with running_server(database, next_minute) as port:
        restarted_stats = service_counts(port, codes)
        restarted_snapshot = saved_rows(database)
        code = sequence["minute241SanaCode"]
        post_restart = request(port, "GET", f"/s/{code}", clients=(client,))
        after_stats = service_counts(port, codes)
        after_snapshot = saved_rows(database)

    result = {
        "minutes": [current_minute, next_minute],
        "statusesBeforeRestart": statuses,
        "beforeRestart": {"counts": before_stats, "events": before_snapshot["events"]},
        "afterRestartBeforeWrite": {"counts": restarted_stats, "events": restarted_snapshot["events"]},
        "statusAfterRestart": post_restart.status,
        "afterNewRedirect": {"counts": after_stats, "events": after_snapshot["events"]},
    }
    assert statuses == [302, 302, 302, 302, 302, 429], result
    assert before_stats == restarted_stats == project_counts(before_snapshot) == {"map": 3, "menu": 2}, result
    assert restarted_snapshot == before_snapshot and before_snapshot["events"] == 5, result
    assert post_restart.status == 302, result
    assert after_stats == project_counts(after_snapshot) == {"map": 4, "menu": 2}, result
    assert after_snapshot["events"] == 6, result
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as home:
        result = walkthrough(Path(home) / "restart.sqlite")
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
