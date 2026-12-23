"""The machines the SaaS's workflows run on.

The SaaS is private: a job on GitHub's machines spends the organization's Actions budget, and once the budget is spent
GitHub refuses the job without starting it. The test jobs (test.yml and the e2e.yml it calls) ask for the labels of
ERPlora's self-hosted runners, which spend nothing: a job that asks for a label GitHub's machines carry too
(ubuntu-latest) and waits in the queue with no self-hosted runner idle goes to GitHub's machines, and is refused there.
The jobs that deploy, roll back or report the nightly ask for ubuntu-24.04 (or BUILD_RUNNER's label), which no
self-hosted runner carries, so those only run on GitHub's machines."""

from pathlib import Path

import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
SELF_HOSTED = ["self-hosted", "linux", "x64"]
RUNNER_LABELS = {"self-hosted", "linux", "x64", "erplora", "ubuntu-latest"}
TEST_WORKFLOWS = ("test.yml", "e2e.yml")


def jobs(name):
    return (yaml.safe_load((WORKFLOWS / name).read_text()).get("jobs") or {}).items()


def runs_on(outside=False):
    return {
        f"{path.name} › {job}": spec["runs-on"]
        for path in sorted(WORKFLOWS.glob("*.yml"))
        if (path.name in TEST_WORKFLOWS) != outside
        for job, spec in jobs(path.name)
        if "runs-on" in spec
    }


def lands_on_a_self_hosted_runner(labels):
    return set([labels] if isinstance(labels, str) else labels) <= RUNNER_LABELS


def test_every_test_job_asks_for_the_self_hosted_runners():
    labels = runs_on()
    assert {"test.yml › python", "test.yml › test", "e2e.yml › e2e"} <= set(labels)
    assert labels == dict.fromkeys(labels, SELF_HOSTED)


def test_no_other_job_can_land_on_a_self_hosted_runner():
    others = runs_on(outside=True)
    assert "deploy.yml › deploy" in others and "rollback.yml › rollback" in others
    assert {where: labels for where, labels in others.items() if lands_on_a_self_hosted_runner(labels)} == {}
