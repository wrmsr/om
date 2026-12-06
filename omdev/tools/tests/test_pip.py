import os.path

from ..pip import Cli


def test_filter_dev_deps(tmp_path) -> None:
    req_file = os.path.join(str(tmp_path), 'requirements.txt')
    with open(req_file, 'w') as f:
        f.write(
            'aiomysql==0.3.2\n'
            '-e git+https://example.com/pkg.git#egg=pkg\n'
            'pydevd-pycharm==251.0\n'
            'anyio==4.16.0\n',
        )

    Cli(['filter-dev-deps', '-wq', req_file])()

    with open(req_file) as f:
        assert f.read() == (
            'aiomysql==0.3.2\n'
            'anyio==4.16.0\n'
        )
