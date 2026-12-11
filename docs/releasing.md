# Versioned release checklist

This repository is currently an alpha project at version 0.1.0. Use this checklist for the first tagged release and each later version.

## Before preparing a release

- [ ] Select the project's license with the maintainers and add the corresponding `LICENSE` file. The repository currently has no selected license; do not publish a package as open-source until this is resolved.
- [ ] Agree on a version number and update both `[project].version` in `pyproject.toml` and `__version__` in `src/agent_replay_lab/__init__.py`.
- [ ] Confirm the supported Python classifiers and CI matrix match.
- [ ] Update the changelog or release notes with user-visible changes, compatibility notes, and known limitations.
- [ ] Open and merge changes through pull requests. Require successful build, artifact-install smoke checks, and tests on Python 3.11–3.14.

## Build and inspect artifacts

From a clean checkout of the release commit:

```shell
python -m pip install --upgrade build
python -m build
```

Confirm both the source archive and wheel exist in `dist/`. Install each in a clean environment and verify the command works:

```shell
python -m venv .release-smoke
# Activate the environment, then:
python -m pip install dist/agent_replay_lab-VERSION-py3-none-any.whl
agent-replay-lab --help
```

Repeat with the source archive. Run the test suite from the release commit.

## Tag and publish

1. Create a signed or annotated version tag such as `v0.1.0` on the approved release commit.
2. Create a GitHub release with notes and attach the exact wheel and source archive that passed CI.
3. Publish to a package index only after the license is selected and package ownership, metadata, and credentials have been reviewed.
4. Verify installation from the published artifacts in a clean environment and record the resulting release URL.

There is no automated publishing workflow. This checklist does not publish artifacts or create tags.
