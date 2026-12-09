import os.path
import shutil
import subprocess

import pytest


##


@pytest.mark.skipif(shutil.which('node') is None, reason='node not installed')
def test_mux_web_javascript():
    script = os.path.join(os.path.dirname(__file__), 'js', 'testall.mjs')
    res = subprocess.run(  # noqa: S603
        ['node', script],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert res.returncode == 0, f'JS tests failed:\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}'
