"""The machines the SaaS's workflows run on.

The repository is private: a job on GitHub's machines spends the organization's Actions budget, and once it is spent
GitHub ends the job in red without starting it. The checks of a push (test.yml and the e2e.yml it calls) ask for the
labels of ERPlora's self-hosted runner, which spends nothing and GitHub's machines do not carry. The jobs that deploy,
roll back, build the image or run at night ask for ubuntu-24.04 (or BUILD_RUNNER's label), which no self-hosted runner
carries: a self-hosted runner never gets AWS credentials."""

from pathlib import Path

import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
SELF_HOSTED = ["self-hosted", "linux", "x64"]
# e2e.yml serves the checks and the nightly: every spec, which only the nightly asks for, runs on GitHub's machines.
SELF_HOSTED_BUT_AT_NIGHT = (
    """${{ fromJSON(inputs.specs == 'all' && '"ubuntu-24.04"' || '["self-hosted", "linux", "x64"]') }}"""
)
GITHUB_MACHINES = {"ubuntu-24.04", "${{ vars.BUILD_RUNNER || 'ubuntu-24.04-arm' }}"}
CHECKS = {"test.yml": SELF_HOSTED, "e2e.yml": SELF_HOSTED_BUT_AT_NIGHT}


def jobs():
    return {
        (path.name, job): spec
        for path in sorted(WORKFLOWS.glob("*.yml"))
        for job, spec in yaml.safe_load(path.read_text())["jobs"].items()
        if "runs-on" in spec
    }


def test_the_checks_of_a_push_run_on_the_self_hosted_runner():
    labels = {where: spec["runs-on"] for where, spec in jobs().items() if where[0] in CHECKS}
    assert {("test.yml", "python"), ("test.yml", "test"), ("e2e.yml", "pick"), ("e2e.yml", "e2e")} <= set(labels)
    assert labels == {where: CHECKS[where[0]] for where in labels}


def test_every_other_job_runs_on_githubs_machines():
    labels = {where: str(spec["runs-on"]) for where, spec in jobs().items() if where[0] not in CHECKS}
    assert {("deploy.yml", "deploy"), ("rollback.yml", "rollback"), ("nightly.yml", "report")} <= set(labels)
    assert {where: label for where, label in labels.items() if label not in GITHUB_MACHINES} == {}


def test_no_job_of_the_self_hosted_runner_can_ask_for_aws_credentials():
    checks = {where: spec for where, spec in jobs().items() if where[0] in CHECKS}
    assert {where: spec.get("permissions") for where, spec in checks.items()} == dict.fromkeys(
        checks, {"contents": "read"}
    )
