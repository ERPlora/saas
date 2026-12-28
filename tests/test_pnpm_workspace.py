"""The pnpm workspace of the SaaS, which installs the packages/ui submodule as @erplora/ui.

pnpm reads ``patchedDependencies`` only from the workspace's root: a patch that @erplora/ui declares in its own
``pnpm-workspace.yaml`` does nothing here unless this one names it too.
"""

from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent


def patched(workspace: Path) -> set[str]:
    return set(yaml.safe_load(workspace.read_text(encoding="utf-8"))["patchedDependencies"])


def test_every_dependency_the_ui_library_patches_is_patched_here():
    assert patched(REPO / "packages" / "ui" / "pnpm-workspace.yaml") - patched(REPO / "pnpm-workspace.yaml") == set()
