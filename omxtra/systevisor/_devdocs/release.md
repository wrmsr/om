# Release and artifact checklist

## Required checks

Run from the repository root:

```text
make gen-amalg
./python -m ruff check omxtra/systevisor
./python -m mypy omxtra/systevisor
./python -m flake8 omxtra/systevisor/_bin/systevisor.py
./python -m pytest -q omxtra/systevisor/tests
VENV=8 ./python -m unittest discover -s omxtra/systevisor/tests -t .
make fix gen check
```

The checked generation test (`test_amalgamated_artifact_is_up_to_date` in `tests/test_sourceguards.py`) compares the
regenerated artifact byte-for-byte against `omxtra/systevisor/_bin/systevisor.py`.

## Artifact properties

- `_bin/systevisor.py` starts with the generated/amalgamation markers required by self-update.
- Its top-level imports remain in the standard-library allowlist.
- It loads and executes from an unrelated directory under isolated CPython 3.8.
- `config-check`, `--help`, and service-template rendering work without the checkout on `PYTHONPATH`.
- Production globals pass the collision guard; no non-prefixed definition may silently overwrite another module when
  flattened.
- `kill`, `killpg`, and `wait*` remain confined to `runtime/processes.py`; production code contains no subprocess use.

## Optional platform gates

With an explicitly available Docker daemon, run:

```text
SYSTEVISOR_DOCKER_TESTS=1 ./python -m pytest -q omxtra/systevisor/tests/test_docker.py
```

This proves Python 3.8 PID-1 collection execution plus successful self-update and injected candidate-resume rollback
inside separate automatically cleaned containers. Linux cgroup/namespace tests requiring a delegated root and Darwin
libproc/launchd host checks remain explicit host gates; an unsupported environment must skip or reject clearly rather
than weakening the contract.

## Publishing

Publish by copying the generated artifact to a new immutable/versioned path, checking its digest, and then atomically
updating the deployment's selected path or invoking the running manager's `self-update` with the versioned path. Keep
the previous artifact readable until the update operation reaches a terminal state so rollback remains possible.
