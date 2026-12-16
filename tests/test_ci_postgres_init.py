"""Every Postgres the CI starts runs under an init as the container's process 1, never as the postmaster itself.

Docker runs a health check as `/bin/sh -c "pg_isready …"`. When the check outlives its timeout, Docker kills the shell
and the kernel hands pg_isready to process 1. A postmaster that reaps a child it never started, exiting with code 2,
takes it for a crashed backend and restarts the server, cutting the connection of every test running at that moment."""

import re
from pathlib import Path

import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
POSTGRES_IMAGE = re.compile(r"(^|/)(postgres|pgvector/pgvector):")


def postgres_services():
    for path in sorted(WORKFLOWS.glob("*.yml")):
        for job_name, job in (yaml.safe_load(path.read_text()).get("jobs") or {}).items():
            for name, service in (job.get("services") or {}).items():
                if POSTGRES_IMAGE.search(service.get("image", "")):
                    yield f"{path.name} › {job_name} › {name}", "--init" in service.get("options", "").split()


def test_the_postgres_of_the_python_tests_and_of_the_e2e_are_found():
    found = {where for where, _ in postgres_services()}
    assert {"test.yml › python › postgres", "e2e.yml › e2e › postgres"} <= found


def test_every_postgres_the_ci_starts_runs_under_an_init():
    assert [where for where, has_init in postgres_services() if not has_init] == []
