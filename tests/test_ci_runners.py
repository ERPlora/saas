"""The machines the SaaS's workflows run on.

The test jobs (test.yml and the e2e.yml it calls) ask for ubuntu-latest, a label that GitHub's machines and ERPlora's
self-hosted runners both carry, so whichever is free first takes the job: with the self-hosted runners stopped,
everything runs on GitHub's. The jobs that deploy, roll back or report the nightly ask for ubuntu-24.04 (or
BUILD_RUNNER's label), which no self-hosted runner carries, so those only run on GitHub's machines."""

from pathlib import Path

import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
SHARED_LABEL = "ubuntu-latest"
TEST_WORKFLOWS = ("test.yml", "e2e.yml")


def jobs(name):
    return (yaml.safe_load((WORKFLOWS / name).read_text()).get("jobs") or {}).items()


def test_every_test_job_asks_for_the_label_both_kinds_of_runner_share():
    labels = {
        f"{name} › {job}": spec.get("runs-on") for name in TEST_WORKFLOWS for job, spec in jobs(name) if "runs-on" in spec
    }
    assert {"test.yml › python", "test.yml › test", "e2e.yml › e2e"} <= set(labels)
    assert labels == dict.fromkeys(labels, SHARED_LABEL)


def test_no_other_job_can_land_on_a_self_hosted_runner():
    others = {
        f"{path.name} › {job}": spec.get("runs-on")
        for path in sorted(WORKFLOWS.glob("*.yml"))
        if path.name not in TEST_WORKFLOWS
        for job, spec in jobs(path.name)
        if "runs-on" in spec
    }
    assert "deploy.yml › deploy" in others and "rollback.yml › rollback" in others
    assert {where: label for where, label in others.items() if SHARED_LABEL in str(label)} == {}
