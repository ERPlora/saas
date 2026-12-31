"""The machines the SaaS's workflows run on: GitHub's own, every job.

The repository is public, so GitHub's machines cost nothing and no job waits for a machine of ERPlora's. A self-hosted
runner takes a job when it carries every label the job asks for, so each job asks for one no such runner carries:
ubuntu-24.04, or BUILD_RUNNER's for the image."""

from pathlib import Path

import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
GITHUB_MACHINES = {"ubuntu-24.04", "${{ vars.BUILD_RUNNER || 'ubuntu-24.04-arm' }}"}


def runs_on():
    return {
        f"{path.name} › {job}": spec["runs-on"]
        for path in sorted(WORKFLOWS.glob("*.yml"))
        for job, spec in yaml.safe_load(path.read_text())["jobs"].items()
        if "runs-on" in spec
    }


def test_every_job_runs_on_githubs_machines():
    labels = runs_on()
    assert {"test.yml › python", "test.yml › test", "e2e.yml › e2e", "deploy.yml › deploy"} <= set(labels)
    assert {where: label for where, label in labels.items() if str(label) not in GITHUB_MACHINES} == {}
