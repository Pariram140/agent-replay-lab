# Contributing

Agent Replay Lab is developed in small, reviewable pull requests. Please open one feature branch and one pull request for each planned task.

## Local setup

Python 3.11 or newer is required.

```shell
python -m venv .venv
python -m pip install --upgrade pip
python -m pip install -e ".[test]"
```

## Validate changes

After installing the package, inspect a local database with:\n\n\`\`\`shell\nagent-replay-lab --database ./runs.sqlite3 runs\nagent-replay-lab --database ./runs.sqlite3 show RUN_ID\n\`\`\`\n\nRun the same checks used by pull request CI:

```shell
python -m pip install build
python -m build
python -m pytest
```

Every pull request runs the build and test suite on Python 3.11, 3.12, 3.13, and 3.14. Keep each change focused and include tests for new behavior.
