"""Tests of local_deploy.py: the deploy of the saas from the Mac.

    python3 -m unittest discover -s .github/scripts -p '*_test.py'

Each test deploys from a throwaway origin (main and pre, with a submodule) that carries the real shared scripts and a
stand-in for docker/image.test.sh and ecs_deploy.py, each tested on its own. gh, aws, docker and curl are fakes first on
the PATH that log their calls and answer from FAKE_* variables. Only the standard library.
"""

from __future__ import annotations

import fcntl
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "local_deploy.py"
SHARED = ("deploy-env.sh", "deploy-order.sh", "next-version.sh", "ecr-image.sh", "publish-release.sh",
          "check-readyz.sh")
REGISTRY = "111122223333.dkr.ecr.eu-west-1.amazonaws.com"
VARIABLES = {
    "AWS_REGION": "eu-west-1",
    "ALB_DNS_NAME": "alb.example.com",
    "AWS_DEPLOY_ROLE_ARN": "arn:aws:iam::111122223333:role/gha-deploy-saas",
    "AWS_DEPLOY_ROLE_ARN_PRE": "arn:aws:iam::111122223333:role/gha-deploy-saas-pre",
}
AWS_CONFIG = """[profile local-deploy-saas]
region = eu-west-1
credential_process = /bin/helper credential-process --role-arn prod

[profile local-deploy-saas-pre]
region = eu-west-1
credential_process = /bin/helper credential-process --role-arn pre
"""

FAKE_GH = """#!/usr/bin/env bash
echo "gh $*" >> "$CALLS_LOG"
case "$1 $2" in
  "repo clone") shift 3; [ "$1" != -- ] || shift; exec git clone --quiet "$@" "$ORIGIN" "$CLONE_INTO" ;;
  "variable list") echo "$FAKE_VARIABLES" ;;
  "api repos/"*"/workflows/"*) echo "${FAKE_WORKFLOW:-active}" ;;
  "api "*) echo "${FAKE_PASSED:-1}" ;;
  "run list")
    if [ -n "${FAKE_STARTS_MEANWHILE:-}" ] && grep -q '^docker buildx' "$CALLS_LOG"; then FAKE_RUNNING=deploy.yml; fi
    case "$*" in *"${FAKE_RUNNING:-none}"*) echo https://github.com/run/7 ;; esac ;;
  "release create") exit "${FAKE_RELEASE_EXIT:-0}" ;;
esac
"""
FAKE_AWS = """#!/usr/bin/env bash
if [ "$1" = configure ]; then
  profile="${@: -1}"
  line="$(grep -A2 "^\\[profile $profile\\]" "$HOME/.aws/config" | grep '^credential_process')" || exit 255
  echo "${line#credential_process = }"
  exit 0
fi
echo "aws $*" >> "$CALLS_LOG"
{ echo "profile=$AWS_PROFILE key=${AWS_ACCESS_KEY_ID:-}"; cat "$AWS_CONFIG_FILE"; } > "$SESSION_LOG"
case "$1 $2" in
  "sts get-caller-identity") [ -z "${FAKE_NO_SESSION:-}" ] || exit 255; echo 111122223333 ;;
  "ssm get-parameter")
    if [ -n "${FAKE_RUNS_MEANWHILE:-}" ] && grep -q '^docker buildx' "$CALLS_LOG"; then FAKE_RUNS="$FAKE_RUNS_MEANWHILE"; fi
    echo "$FAKE_RUNS" ;;
  "ecr get-login-password") echo secret ;;
  "ecr describe-images")
    if [ -n "${FAKE_IN_ECR:-}" ] || grep -q '^docker push' "$CALLS_LOG"; then exit 0; fi
    echo "An error occurred (ImageNotFoundException)" >&2
    exit 254 ;;
esac
"""
FAKE_DOCKER = """#!/usr/bin/env bash
echo "docker $*" >> "$CALLS_LOG"
if [ "$1" = login ]; then cat > /dev/null; fi
if [ "$1" = buildx ]; then
  echo "built from $(git rev-parse HEAD) with $(cat packages/ui/package.json)" >> "$CALLS_LOG"
  exit "${FAKE_BUILD_EXIT:-0}"
fi
"""
FAKE_CURL = """#!/usr/bin/env bash
echo "curl $*" >> "$CALLS_LOG"
exit "${FAKE_CURL_EXIT:-0}"
"""
IMAGE_TEST = """echo "image.test.sh $1" >> "$CALLS_LOG"
exit "${FAKE_IMAGE_TEST_EXIT:-0}"
"""
ECS_DEPLOY = """import os, sys
names = ("ENVIRONMENT", "AWS_REGION", "REGISTRY", "IMAGE_TAG", "CONFIRM_PROTECTED", "CLUSTER")
with open(os.environ["CALLS_LOG"], "a") as calls:
    print("ecs_deploy.py", *(f"{name}={os.environ.get(name)}" for name in names), file=calls)
sys.exit(int(os.environ.get("FAKE_ECS_EXIT", "0")))
"""


def git(folder: Path, *arguments: str) -> str:
    return subprocess.run(["git", "-C", str(folder), *arguments], capture_output=True, text=True, check=True
                          ).stdout.strip()


class LocalDeployCase(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.home = self.root / "home"
        (self.home / ".aws").mkdir(parents=True)
        (self.home / ".aws" / "config").write_text(AWS_CONFIG)
        gitconfig = self.root / "gitconfig"
        gitconfig.write_text("[user]\nname = ci\nemail = ci@example.com\n[protocol \"file\"]\nallow = always\n"
                             "[advice]\ndetachedHead = false\n")
        self.calls_log, self.session_log = self.root / "calls.log", self.root / "session.log"
        self.calls_log.touch()
        self.temporary = self.root / "tmp"
        self.temporary.mkdir()
        self.environ = {
            "PATH": f"{self.binaries()}:{os.environ['PATH']}", "HOME": str(self.home), "TMPDIR": str(self.temporary),
            "GIT_CONFIG_GLOBAL": str(gitconfig), "GIT_CONFIG_NOSYSTEM": "1", "CALLS_LOG": str(self.calls_log),
            "SESSION_LOG": str(self.session_log), "ORIGIN": str(self.root / "origin"),
        }
        with_git = unittest.mock.patch.dict(os.environ, self.environ)
        with_git.start()
        self.addCleanup(with_git.stop)
        self.build_origin()

    def binaries(self) -> Path:
        folder = self.root / "bin"
        folder.mkdir()
        clone_into = FAKE_GH.replace('shift 3;', 'CLONE_INTO="$4"; shift 4;')
        for name, script in (("gh", clone_into), ("aws", FAKE_AWS), ("docker", FAKE_DOCKER), ("curl", FAKE_CURL)):
            (folder / name).write_text(script)
            (folder / name).chmod(0o755)
        return folder

    def build_origin(self) -> None:
        """main: before (without the shared scripts) - old - new; pre: old - trial."""
        ui, self.origin = self.root / "ui", self.root / "origin"
        subprocess.run(["git", "init", "--quiet", "-b", "main", str(ui)], check=True)
        (ui / "package.json").write_text("ui")
        self.commit(ui, "ui")
        subprocess.run(["git", "init", "--quiet", "-b", "main", str(self.origin)], check=True)
        scripts = self.origin / ".github" / "scripts"
        scripts.mkdir(parents=True)
        shutil.copy(HERE / "deploy-env.sh", scripts)
        self.before = self.commit(self.origin, "before")
        for name in SHARED:
            shutil.copy(HERE / name, scripts)
        (scripts / "ecs_deploy.py").write_text(ECS_DEPLOY)
        (self.origin / "docker").mkdir()
        (self.origin / "docker" / "image.test.sh").write_text(IMAGE_TEST)
        git(self.origin, "submodule", "--quiet", "add", str(ui), "packages/ui")
        self.old = self.commit(self.origin, "old")
        git(self.origin, "switch", "--quiet", "-c", "pre")
        self.trial = self.commit(self.origin, "trial")
        git(self.origin, "switch", "--quiet", "main")
        self.new = self.commit(self.origin, "new")

    def commit(self, folder: Path, message: str) -> str:
        git(folder, "add", "--all")
        git(folder, "commit", "--quiet", "--allow-empty", "-m", message)
        return git(folder, "rev-parse", "HEAD")

    def deploy(self, *arguments: str, variables: dict[str, str] = VARIABLES, **fakes: str):
        listed = "\n".join(f"{name}={value}" for name, value in variables.items())
        environ = {**os.environ, "FAKE_VARIABLES": listed, "FAKE_RUNS": self.old, **fakes}
        self.calls_log.write_text("")
        done = subprocess.run([sys.executable, str(SCRIPT), *arguments], env=environ, cwd=self.root,
                              capture_output=True, text=True, check=False)
        self.output = done.stdout + done.stderr
        self.calls = self.calls_log.read_text().splitlines()
        self.assertEqual(list(self.temporary.iterdir()), [], "it leaves nothing behind")
        return done.returncode

    def assert_refused(self, message: str) -> None:
        """Nothing was written: no image, no release, no service."""
        self.assertIn(message, self.output)
        self.assertEqual(self.writes(), [])

    def writes(self) -> list[str]:
        marks = ("docker ", "gh release", "ecs_deploy.py", "image.test.sh")
        return [call for call in self.calls if call.startswith(marks)]


class DeployTest(LocalDeployCase):
    def test_prod_goes_through_every_step_of_the_workflow_in_order(self):
        self.assertEqual(self.deploy("prod"), 0, self.output)
        image = f"{REGISTRY}/erplora/saas:{self.new}"
        writes = self.writes()
        self.assertEqual(writes[:4], [
            f"docker login --username AWS --password-stdin {REGISTRY}",
            f"docker buildx build --platform linux/arm64 --provenance=false --sbom=false --load -t {image} .",
            f"image.test.sh {image}",
            f"docker push {image}",
        ])
        self.assertRegex(writes[4], rf"^gh release create saas-v[\d.]+\.1 --target {self.new} ")
        self.assertEqual(writes[5:], [
            f"ecs_deploy.py ENVIRONMENT=prod AWS_REGION=eu-west-1 REGISTRY={REGISTRY} IMAGE_TAG={self.new} "
            "CONFIRM_PROTECTED= CLUSTER=None"])
        self.assertIn("alb.example.com:443 https://erplora.com/readyz", self.calls[-1])
        self.assertIn(f"built from {self.new} with ui", self.calls)
        self.assertIn(f"the saas runs {self.new} in prod", self.output)

    def test_pre_deploys_its_own_branch_without_a_release(self):
        self.assertEqual(self.deploy("pre"), 0, self.output)
        self.assertIn(f"docker push {REGISTRY}/erplora/saas-pre:{self.trial}", self.calls)
        self.assertIn(f"ENVIRONMENT=pre AWS_REGION=eu-west-1 REGISTRY={REGISTRY} IMAGE_TAG={self.trial}",
                      "\n".join(self.calls))
        self.assertIn("https://pre.erplora.com/readyz", self.calls[-1])
        self.assertNotIn("gh release", "\n".join(self.calls))

    def test_the_session_is_the_environments_own_and_carries_the_commit(self):
        self.deploy("pre", AWS_ACCESS_KEY_ID="someone-else", AWS_PROFILE="other")
        session = self.session_log.read_text()
        self.assertIn("profile=local-deploy-saas-pre key=\n", session)
        self.assertIn(f"/bin/helper credential-process --role-arn pre --role-session-name deploy-{self.trial}\n",
                      session)
        self.assertNotIn("--role-arn prod", session)

    def test_an_image_already_in_ecr_is_neither_built_nor_tested_again(self):
        self.assertEqual(self.deploy("prod", FAKE_IN_ECR="1"), 0, self.output)
        self.assertEqual([call.split()[0] for call in self.writes()], ["docker", "gh", "ecs_deploy.py"])

    def test_the_protected_settings_are_confirmed_by_hand(self):
        self.deploy("prod", "--confirm-protected", "STRIPE_EXPECTED_MODE=live", CLUSTER="other")
        self.assertIn("CONFIRM_PROTECTED=STRIPE_EXPECTED_MODE=live CLUSTER=None", "\n".join(self.calls))

    def test_an_earlier_commit_of_the_branch_can_be_named(self):
        self.assertEqual(self.deploy("prod", self.old[:12], FAKE_RUNS=self.before), 0, self.output)
        self.assertIn(f"docker push {REGISTRY}/erplora/saas:{self.old}", self.calls)


class GuardsTest(LocalDeployCase):
    def test_a_commit_that_is_not_on_the_branch_of_its_environment_is_refused(self):
        self.assertEqual(self.deploy("prod", self.trial), 1)
        self.assert_refused(f"{self.trial} is not on origin/main")

    def test_a_commit_that_does_not_exist_is_refused(self):
        self.assertEqual(self.deploy("prod", "f" * 40), 1)
        self.assert_refused("is not on origin/main")

    def test_an_older_commit_than_the_running_one_deploys_nothing(self):
        self.assertEqual(self.deploy("prod", self.old, FAKE_RUNS=self.new), 0, self.output)
        self.assert_refused("nothing to deploy")

    def test_a_commit_whose_tests_have_not_passed_is_refused(self):
        self.assertEqual(self.deploy("prod", FAKE_PASSED="0"), 1)
        self.assert_refused(f"`test / test` has not passed on {self.new}")

    def test_a_deploy_or_a_rollback_of_the_branch_running_on_github_is_waited_for(self):
        for workflow in ("deploy.yml", "rollback.yml"):
            with self.subTest(workflow):
                self.assertEqual(self.deploy("prod", FAKE_RUNNING=workflow), 1)
                self.assert_refused("https://github.com/run/7")

    def test_deploys_frozen_by_disabling_the_workflow_are_frozen_here_too(self):
        self.assertEqual(self.deploy("prod", FAKE_WORKFLOW="disabled_manually"), 1)
        self.assert_refused("deploy.yml is disabled_manually: deploys are frozen")

    def test_what_github_does_while_the_image_is_built_counts(self):
        self.assertEqual(self.deploy("prod", FAKE_STARTS_MEANWHILE="1"), 1)
        self.assertIn("https://github.com/run/7", self.output)
        self.assertTrue(self.writes()[-1].startswith("docker push"), self.writes())
        self.assertEqual(self.deploy("prod", self.old, FAKE_RUNS=self.before, FAKE_RUNS_MEANWHILE=self.new), 0)
        self.assertIn("nothing to deploy", self.output)
        self.assertTrue(self.writes()[-1].startswith("docker push"), self.writes())

    def test_two_deploys_of_one_environment_never_overlap(self):
        self.assertEqual(self.deploy("prod"), 0, self.output)
        (lock,) = (self.home / ".cache").glob("*prod*")
        with lock.open("w") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            self.assertEqual(self.deploy("prod"), 1)
            self.assert_refused("another deploy to prod is running on this machine")
            self.assertEqual(self.deploy("pre"), 0, self.output)

    def test_a_missing_repository_variable_is_refused_by_name(self):
        for name in ("AWS_REGION", "ALB_DNS_NAME", "AWS_DEPLOY_ROLE_ARN"):
            with self.subTest(name):
                variables = {key: value for key, value in VARIABLES.items() if key != name}
                self.assertEqual(self.deploy("prod", variables=variables), 1)
                self.assert_refused(name)

    def test_a_missing_profile_is_refused(self):
        (self.home / ".aws" / "config").write_text("")
        self.assertEqual(self.deploy("prod"), 1)
        self.assert_refused("the AWS CLI has no profile local-deploy-saas")

    def test_credentials_that_do_not_work_are_refused(self):
        self.assertNotEqual(self.deploy("prod", FAKE_NO_SESSION="1"), 0)
        self.assert_refused("Sign in to AWS: failed")

    def test_a_commit_without_the_shared_scripts_is_refused(self):
        self.assertEqual(self.deploy("prod", self.before), 1)
        self.assert_refused(f"{self.before} is older than the deploy from the Mac")

    def test_a_step_that_fails_stops_the_deploy_there(self):
        cases = {"FAKE_BUILD_EXIT": ("Build the image", "docker buildx"),
                 "FAKE_IMAGE_TEST_EXIT": ("Test the image", "image.test.sh"),
                 "FAKE_RELEASE_EXIT": ("Tag and publish the release", "gh release"),
                 "FAKE_ECS_EXIT": ("Register revisions, migrate, update the services", "ecs_deploy.py")}
        for fake, (title, last) in cases.items():
            with self.subTest(title):
                self.assertEqual(self.deploy("prod", **{fake: "3"}), 3)
                self.assertIn(f"::error::{title}: failed", self.output)
                self.assertTrue(self.writes()[-1].startswith(last), self.writes())

    def test_an_environment_that_is_not_ready_fails(self):
        self.assertEqual(self.deploy("prod", FAKE_CURL_EXIT="22"), 22)
        self.assertIn("::error::Check /readyz: failed", self.output)


class SamePathTest(unittest.TestCase):
    def test_every_script_of_the_workflow_runs_from_the_mac_too(self):
        workflow = (HERE.parent / "workflows" / "deploy.yml").read_text()
        scripts = {Path(path).name for path in re.findall(r"run: (?:bash|python3) (\S+)", workflow)}
        self.assertLessEqual({*SHARED, "ecs_deploy.py", "image.test.sh"} - {"next-version.sh"}, scripts)
        source = SCRIPT.read_text()
        self.assertEqual({name for name in scripts if name not in source}, set())


class RehearsalTest(LocalDeployCase):
    def test_it_tells_what_the_deploy_would_do_and_writes_nothing(self):
        self.assertEqual(self.deploy("prod", "--dry-run"), 0, self.output)
        self.assertEqual(self.writes(), [])
        for told in (self.new, f"prod runs {self.old}", f"{REGISTRY}/erplora/saas:{self.new} is not in ECR yet",
                     "erplora-prod-saas-migrate", "services: saas", "would publish a release"):
            self.assertIn(told, self.output)

    def test_without_the_profile_it_tells_the_rest_and_what_is_missing(self):
        (self.home / ".aws" / "config").write_text("")
        self.assertEqual(self.deploy("pre", "--dry-run", FAKE_PASSED="0"), 1)
        self.assertEqual([call for call in self.calls if call.startswith("aws ")], [])
        for told in (f"erplora/saas-pre:{self.trial}", "services: saas-pre", "no profile local-deploy-saas-pre",
                     "`test / test` has not passed"):
            self.assertIn(told, self.output)


if __name__ == "__main__":
    unittest.main()
