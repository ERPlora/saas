#!/usr/bin/env python3
"""Deploys the saas to prod or pre from the Mac, as deploy.yml does from GitHub: for when GitHub's machines do not start
the workflow (the organization's Actions budget is spent). It runs the workflow's own scripts, those of the commit it
deploys, in a fresh clone of ERPlora/saas: nothing of a local checkout goes in.

  python3 .github/scripts/local_deploy.py prod                 the head of main
  python3 .github/scripts/local_deploy.py pre                  the head of pre
  python3 .github/scripts/local_deploy.py prod <commit>        an earlier commit of the branch
  python3 .github/scripts/local_deploy.py prod --dry-run       tells what it would do and what stops it; writes nothing

Like the workflow, it refuses a commit that is not on the environment's branch or whose tests (the check `test / test`)
have not passed, deploys nothing over a newer commit, pushes no image that fails docker/image.test.sh, never overlaps
another deploy or rollback of the environment, and ends by checking /readyz. A release is not redeployed from here.

Needs git, gh (signed in), docker and the AWS CLI with the profile local-deploy-saas (prod) or local-deploy-saas-pre
(ERPlora/aws docs/local-deploy.md): the one of an environment cannot touch the other. Only the standard library.
"""

from __future__ import annotations

import argparse
import configparser
import contextlib
import fcntl
import os
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from ecs_common import PROJECT, Stop, error, main, refusal, run
from ecs_deploy import FAMILIES, NOT_YET, SERVICES

REPO = f"ERPlora/{PROJECT}"
BRANCHES = {"prod": "main", "pre": "pre"}
SCRIPTS = ".github/scripts"
# The check of test.yml, which deploy.yml and ci.yml run as their job `test`.
TESTS = "test / test"
# What the workflow leaves unset; a credential in the shell would win over the profile.
NOT_INHERITED = ("CLUSTER", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN")


@dataclass
class Deploy:
    environment: str
    commit: str
    workdir: Path
    env: dict[str, str] = field(default_factory=dict)

    @property
    def checkout(self) -> Path:
        return self.workdir / PROJECT

    @property
    def branch(self) -> str:
        return BRANCHES[self.environment]

    @property
    def suffix(self) -> str:
        return "" if self.environment == "prod" else "-pre"

    @property
    def profile(self) -> str:
        return f"local-deploy-{PROJECT}{self.suffix}"

    def read(self, *command: str) -> str:
        return run(list(command), cwd=self.checkout, env=self.env)

    def step(self, title: str, *command: str) -> dict[str, str]:
        """Runs a step of the workflow and returns what it wrote to its $GITHUB_OUTPUT."""
        print(f"== {title}")
        output = self.workdir / "output"
        output.write_text("")
        try:
            run(list(command), stdout=None, cwd=self.checkout, env={**self.env, "GITHUB_OUTPUT": str(output)})
        except Stop:
            error(f"{title}: failed")
            raise
        return dict(line.split("=", 1) for line in output.read_text().splitlines())

    def script(self, title: str, name: str, *arguments: str) -> dict[str, str]:
        return self.step(title, "bash", f"{SCRIPTS}/{name}", *arguments)


def cloned(arguments: argparse.Namespace, workdir: Path) -> Deploy:
    """A clone of the repository on the commit to deploy: the head of the environment's branch, or the one named, which
    must be on it."""
    deploy = Deploy(arguments.environment, "", workdir,
                    {name: value for name, value in os.environ.items() if name not in NOT_INHERITED})
    run(["gh", "repo", "clone", REPO, str(deploy.checkout), "--", "--quiet", "--no-checkout"], stdout=None)
    head = f"origin/{deploy.branch}"
    wanted = arguments.commit or head
    try:
        deploy.commit = deploy.read("git", "rev-parse", "--verify", "--quiet", f"{wanted}^{{commit}}")
        deploy.read("git", "merge-base", "--is-ancestor", deploy.commit, head)
    except Stop:
        raise refusal(f"{wanted} is not on {head}: only what is there is deployed to {deploy.environment}") from None
    deploy.read("git", "checkout", "--quiet", "--detach", deploy.commit)
    if not (deploy.checkout / SCRIPTS / "ecr-image.sh").is_file():
        raise refusal(f"{deploy.commit} is older than the deploy from the Mac: it lacks the scripts both ways share")
    return deploy


def configure(deploy: Deploy, confirm_protected: str) -> None:
    """The environment variables deploy.yml gives its steps, with the repository's variables read from GitHub."""
    listed = deploy.read("gh", "variable", "list", "--repo", REPO, "--json", "name,value",
                         "--jq", '.[] | "\\(.name)=\\(.value)"')
    deploy.env |= dict(line.split("=", 1) for line in listed.splitlines())
    missing = [name for name in ("AWS_REGION", "ALB_DNS_NAME") if not deploy.env.get(name)]
    if missing:
        raise refusal(f"empty repository variables: {' '.join(missing)} (ERPlora/aws README, step 19)")
    deploy.env |= {
        "PROJECT": PROJECT, "GH_REPO": REPO, "GITHUB_REF": f"refs/heads/{deploy.branch}",
        "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_SHA": deploy.commit, "IMAGE_TAG": deploy.commit,
        "INPUT_ENVIRONMENT": deploy.environment, "INPUT_RELEASE": "", "RELEASE": "",
        "CONFIRM_PROTECTED": confirm_protected, "AWS_PAGER": "",
    }
    picked = deploy.script("Pick the environment of the branch", "deploy-env.sh")
    deploy.env |= {"ENVIRONMENT": picked["environment"], "ECR_REPOSITORY": picked["ecr_repository"],
                   "READYZ_HOST": picked["readyz_host"]}


def name_the_session(deploy: Deploy) -> bool:
    """Points the AWS CLI at the environment's profile, with the session named deploy-<commit>, as CloudTrail shows it.
    False when the machine has no such profile."""
    found = subprocess.run(["aws", "configure", "get", "credential_process", "--profile", deploy.profile],
                           env=deploy.env, capture_output=True, text=True, check=False)
    if found.returncode != 0:
        return False
    config = configparser.RawConfigParser()
    config[f"profile {deploy.profile}"] = {
        "region": deploy.env["AWS_REGION"],
        "credential_process": f"{found.stdout.strip()} --role-session-name deploy-{deploy.commit}"}
    path = deploy.workdir / "aws-config"
    with path.open("w") as written:
        config.write(written)
    deploy.env |= {"AWS_PROFILE": deploy.profile, "AWS_CONFIG_FILE": str(path)}
    return True


def running_on_github(deploy: Deploy) -> list[str]:
    """The deploys and rollbacks of the branch in progress on GitHub, whose lock this machine cannot take."""
    return [f"{url} is running: wait for it" for workflow in ("deploy.yml", "rollback.yml")
            for url in deploy.read("gh", "run", "list", "--repo", REPO, "--workflow", workflow, "--branch",
                                   deploy.branch, "--status", "in_progress", "--json", "url", "--jq", ".[].url"
                                   ).splitlines()]


def frozen(deploy: Deploy) -> list[str]:
    """Deploys are frozen by disabling the workflow."""
    state = deploy.read("gh", "api", f"repos/{REPO}/actions/workflows/deploy.yml", "--jq", ".state")
    return [] if state == "active" else [f"deploy.yml is {state}: deploys are frozen"]


def untested(deploy: Deploy) -> list[str]:
    passed = deploy.read(
        "gh", "api", "--method", "GET", f"repos/{REPO}/commits/{deploy.commit}/check-runs", "-f", f"check_name={TESTS}",
        "-f", "filter=all", "--jq",
        '[.check_runs[] | select(.conclusion == "success" and .app.slug == "github-actions")] | length')
    if passed != "0":
        return []
    return [f"`{TESTS}` has not passed on {deploy.commit}; a branch at that commit runs it (README, «Desplegar desde "
            f"el Mac»): gh api repos/{REPO}/git/refs -f ref=refs/heads/deploy-{deploy.commit[:12]} "
            f"-f sha={deploy.commit}"]


def sign_in(deploy: Deploy) -> None:
    """Only once the profile is there: the account and its registry."""
    try:
        deploy.env["ACCOUNT_ID"] = deploy.read("aws", "sts", "get-caller-identity", "--query", "Account",
                                               "--output", "text")
    except Stop:
        error(f"Sign in to AWS: failed with the profile {deploy.profile} (ERPlora/aws docs/local-deploy.md)")
        raise
    deploy.env["REGISTRY"] = deploy.script("The ECR registry", "ecr-image.sh", "registry")["registry"]


def moves_forward(deploy: Deploy) -> bool:
    return deploy.script("Never back to an older commit", "deploy-order.sh")["deploy"] == "true"


def build(deploy: Deploy) -> None:
    deploy.script("Log in to ECR", "ecr-image.sh", "login")
    found = deploy.script("Check whether the image is already in ECR", "ecr-image.sh", "find")
    if found["exists"] == "true":
        return
    deploy.step("Get the submodules", "git", "submodule", "update", "--quiet", "--init", "--recursive")
    deploy.step("Build the image", "docker", "buildx", "build", "--platform", "linux/arm64", "--provenance=false",
                "--sbom=false", "--load", "-t", found["image"], ".")
    deploy.step("Test the image", "bash", "docker/image.test.sh", found["image"])
    deploy.script("Push the image", "ecr-image.sh", "push")


@contextlib.contextmanager
def locked(environment: str) -> Iterator[None]:
    """The turn of the environment on this machine; the kernel gives it back even if the deploy is killed."""
    path = Path.home() / ".cache" / f"erplora-deploy-{PROJECT}-{environment}.lock"
    path.parent.mkdir(exist_ok=True)
    with path.open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise refusal(f"another deploy to {environment} is running on this machine") from None
        yield


def stop_on(blockers: list[str]) -> None:
    for blocker in blockers:
        error(blocker)
    if blockers:
        raise Stop(1)


def deploy_all(deploy: Deploy) -> None:
    sign_in(deploy)
    if not moves_forward(deploy):
        return
    build(deploy)
    # The build takes minutes: a run of GitHub may have started, or finished with a newer commit, meanwhile.
    stop_on(running_on_github(deploy))
    if not moves_forward(deploy):
        return
    if deploy.environment == "prod":
        deploy.script("Tag and publish the release", "publish-release.sh")
    deploy.script("Check the image exists", "ecr-image.sh", "require")
    deploy.step("Register revisions, migrate, update the services", sys.executable, f"{SCRIPTS}/ecs_deploy.py")
    deploy.script("Check /readyz", "check-readyz.sh")
    print(f"the {PROJECT} runs {deploy.commit} in {deploy.environment}")


def rehearse(deploy: Deploy, signed: bool) -> None:
    prefix = f"erplora-{deploy.environment}"
    names = [*FAMILIES[deploy.environment], *NOT_YET]
    print(f"commit: {deploy.read('git', 'log', '-1', '--format=%H %s', deploy.commit)}")
    print(f"image: {deploy.env['ECR_REPOSITORY']}:{deploy.commit}, built for linux/arm64 unless ECR has it")
    if deploy.environment == "prod":
        print("would publish a release, unless the commit has one")
    print(f"cluster {prefix}, families: {' '.join(f'{prefix}-{name}' for name in names)}")
    print(f"services: {' '.join(f'{name}{deploy.suffix}' for name in (*SERVICES, *NOT_YET))}, then "
          f"https://{deploy.env['READYZ_HOST']}/readyz")
    if signed:
        sign_in(deploy)
        moves_forward(deploy)
        deploy.script("Check whether the image is already in ECR", "ecr-image.sh", "find")


def deploy_from(arguments: argparse.Namespace) -> None:
    with tempfile.TemporaryDirectory() as workdir, locked(arguments.environment):
        deploy = cloned(arguments, Path(workdir))
        configure(deploy, arguments.confirm_protected)
        signed = name_the_session(deploy)
        blockers = frozen(deploy) + untested(deploy) + running_on_github(deploy)
        if not signed:
            blockers.append(f"the AWS CLI has no profile {deploy.profile} (ERPlora/aws docs/local-deploy.md)")
        if arguments.dry_run:
            rehearse(deploy, signed)
        stop_on(blockers)
        if not arguments.dry_run:
            deploy_all(deploy)


def parsed() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Deploys the saas from this machine, with the steps of deploy.yml.")
    parser.add_argument("environment", choices=BRANCHES)
    parser.add_argument("commit", nargs="?", help="a commit of the environment's branch (default: its head)")
    parser.add_argument("--dry-run", action="store_true", help="tell what it would do and what stops it; write nothing")
    parser.add_argument("--confirm-protected", default="", metavar="VAR=value,…",
                        help="prod only: the protected settings of deploy/app-env.json this deploy changes")
    return parser.parse_args()


if __name__ == "__main__":
    raise SystemExit(main(lambda: deploy_from(parsed())))
