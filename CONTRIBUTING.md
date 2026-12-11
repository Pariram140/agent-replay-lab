# Contributing

Agent Replay Lab is developed in small, reviewable pull requests. Please use one feature branch and one pull request for each planned task.

## Local setup

Python 3.11 or newer is required.

```shell
python -m venv .venv
python -m pip install --upgrade pip
python -m pip install -e ".[test]"
```

## Validate changes

Run the same build, artifact-install, and test checks used by pull request CI:

```shell
python -m pip install build
python -m build
python -m pytest
```

GitHub Actions runs the package build, installs the wheel and source archive in clean virtual environments, checks the installed CLI entry point, and runs the tests on Python 3.11, 3.12, 3.13, and 3.14. Keep changes focused and include tests for new behavior.
