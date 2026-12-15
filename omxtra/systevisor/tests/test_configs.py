# ruff: noqa: UP006 UP007 UP045
import json
import os.path
import tempfile
import typing as ta
import unittest

from ..configs.compiling import DefaultConfigCompiler
from ..configs.diagnostics import ConfigDiagnosticStage
from ..configs.models import DependencyCondition
from ..configs.models import DependencyFollow
from ..configs.models import RequirementConfig
from ..configs.models import RestartMode
from ..configs.models import ScheduleActionKind
from ..utils.identities import InstanceId


def _test_cfg_write(path: str, text: str) -> str:
    with open(path, 'w') as handle:
        handle.write(text)
    return path


class TestConfigs(unittest.TestCase):
    def test_split_formats_compile_to_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            _test_cfg_write(
                os.path.join(temp_dir, '00-manager.toml'),
                '[manager]\nidentifier = "test-systevisor"\n\n[api]\nunix_socket = "/tmp/test.sock"\n',
            )
            _test_cfg_write(
                os.path.join(temp_dir, '10-db.json'),
                json.dumps({
                    'units': {
                        'db': {
                            'exec': {'argv': ['redis-server', '--port', '0']},
                            'replicas': 2,
                            'restart': {'mode': 'always'},
                            'resources': {'observe': False},
                        },
                    },
                    'schedules': {
                        'db-cycle': {
                            'cron': '0 3 * * *',
                            'action': {'kind': 'restart', 'target_kind': 'unit', 'target': 'db'},
                        },
                    },
                }),
            )
            _test_cfg_write(
                os.path.join(temp_dir, '20-web.yml'),
                'units:\n'
                '  web:\n'
                '    exec:\n'
                '      argv: [python, -m, example]\n'
                '    dependencies:\n'
                '      requires:\n'
                '        db: running\n'
                'collections:\n'
                '  stack:\n'
                '    units: [db, web]\n',
            )
            _test_cfg_write(os.path.join(temp_dir, 'README.txt'), 'ignored')

            result = DefaultConfigCompiler().compile([temp_dir])

        self.assertTrue(result.is_valid, result.diagnostics)
        snapshot = result.snapshot
        self.assertIsNotNone(snapshot)
        assert snapshot is not None
        self.assertEqual(
            set(snapshot.instances),
            {InstanceId('db:0'), InstanceId('db:1'), InstanceId('web:0')},
        )
        self.assertEqual(snapshot.config.units['db'].restart.mode, RestartMode.ALWAYS)
        self.assertFalse(snapshot.config.units['db'].resources.observe)
        self.assertEqual(snapshot.config.schedules['db-cycle'].action.kind, ScheduleActionKind.RESTART)
        self.assertEqual(
            snapshot.config.units['web'].dependencies.requires,
            {'db': RequirementConfig(condition=DependencyCondition.RUNNING)},
        )
        self.assertEqual(len(snapshot.source_paths), 3)
        self.assertTrue(any(
            provenance.object_path == ('units', 'web', 'exec', 'argv') and provenance.source.endswith('20-web.yml')
            for provenance in snapshot.provenance
        ))

    def test_duplicate_definition_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            for file_name, argv in (('a.json', ['one']), ('b.json', ['two'])):
                _test_cfg_write(
                    os.path.join(temp_dir, file_name),
                    json.dumps({'units': {'same': {'exec': {'argv': argv}}}}),
                )

            result = DefaultConfigCompiler().compile([temp_dir])

        self.assertFalse(result.is_valid)
        self.assertEqual(result.diagnostics[0].stage, ConfigDiagnosticStage.MERGE)
        self.assertEqual(result.diagnostics[0].object_path, ('units', 'same', 'exec', 'argv'))

    def test_unknown_fields_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = _test_cfg_write(os.path.join(temp_dir, 'config.json'), json.dumps({'surprise': True}))

            result = DefaultConfigCompiler().compile([path])

        self.assertFalse(result.is_valid)
        self.assertEqual(result.diagnostics[0].stage, ConfigDiagnosticStage.UNMARSHAL)

    def test_semantic_errors_are_collected(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = _test_cfg_write(
                os.path.join(temp_dir, 'config.json'),
                json.dumps({
                    'units': {
                        'bad name': {
                            'exec': {'argv': []},
                            'replicas': 0,
                            'dependencies': {'requires': {'missing': 'RUNNING'}},
                        },
                    },
                }),
            )

            result = DefaultConfigCompiler().compile([path])

        self.assertFalse(result.is_valid)
        self.assertEqual(
            {diagnostic.code for diagnostic in result.diagnostics},
            {'empty_argv', 'invalid_replicas', 'invalid_unit_name', 'unknown_dependency'},
        )

    def test_ordering_cycle_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = _test_cfg_write(
                os.path.join(temp_dir, 'config.json'),
                json.dumps({
                    'units': {
                        'a': {'exec': {'argv': ['a']}, 'dependencies': {'after': ['b']}},
                        'b': {'exec': {'argv': ['b']}, 'dependencies': {'after': ['a']}},
                    },
                }),
            )

            result = DefaultConfigCompiler().compile([path])

        self.assertFalse(result.is_valid)
        self.assertIn('dependency_cycle', {diagnostic.code for diagnostic in result.diagnostics})

    def test_health_and_empty_collection_policies_are_validated(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = _test_cfg_write(
                os.path.join(temp_dir, 'config.json'),
                json.dumps({
                    'units': {
                        'worker': {
                            'exec': {'argv': ['worker']},
                            'health': [
                                {
                                    'name': 'bad-command',
                                    'role': 'liveness',
                                    'kind': 'command',
                                    'argv': ['bad\u0000argument'],
                                    'interval_secs': 0,
                                },
                                {
                                    'name': 'bad-http',
                                    'role': 'readiness',
                                    'kind': 'http',
                                    'url': 'https://example.com/ready',
                                    'expected_statuses': [99],
                                },
                                {
                                    'name': 'bad-log',
                                    'role': 'liveness',
                                    'kind': 'log_activity',
                                    'channel': 'combined',
                                    'max_quiet_secs': -1,
                                },
                            ],
                        },
                    },
                    'collections': {'empty': {'units': []}},
                }),
            )

            result = DefaultConfigCompiler().compile([path])

        self.assertFalse(result.is_valid)
        expected_codes = {
            'empty_collection',
            'invalid_health_argv',
            'invalid_health_log_policy',
            'invalid_health_statuses',
            'invalid_health_timing',
            'unsupported_health_url',
        }
        actual_codes = {diagnostic.code for diagnostic in result.diagnostics}
        self.assertTrue(expected_codes.issubset(actual_codes), actual_codes)

    def test_digest_ignores_source_file_names(self) -> None:
        with tempfile.TemporaryDirectory() as first_dir, tempfile.TemporaryDirectory() as second_dir:
            data = json.dumps({'units': {'service': {'exec': {'argv': ['service']}}}})
            _test_cfg_write(os.path.join(first_dir, 'a.json'), data)
            _test_cfg_write(os.path.join(second_dir, 'different.json'), data)

            first = DefaultConfigCompiler().compile([first_dir])
            second = DefaultConfigCompiler().compile([second_dir])

        self.assertTrue(first.is_valid)
        self.assertTrue(second.is_valid)
        assert first.snapshot is not None
        assert second.snapshot is not None
        self.assertEqual(first.snapshot.digest, second.snapshot.digest)

    def test_self_update_timing_policy_is_validated(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = _test_cfg_write(
                os.path.join(temp_dir, 'config.json'),
                json.dumps({
                    'manager': {
                        'self_update': {
                            'probe_timeout_secs': 0,
                            'response_grace_secs': -1,
                        },
                    },
                }),
            )

            result = DefaultConfigCompiler().compile([path])

        self.assertFalse(result.is_valid)
        self.assertIn('invalid_self_update_policy', {item.code for item in result.diagnostics})

    def test_requirement_is_a_bare_condition_or_an_object_that_can_follow(self) -> None:
        def compile_web(requires: dict) -> ta.Any:
            with tempfile.TemporaryDirectory() as temp_dir:
                path = _test_cfg_write(
                    os.path.join(temp_dir, 'config.json'),
                    json.dumps({'units': {
                        'db': {'exec': {'argv': ['db']}},
                        'migrations': {'exec': {'argv': ['migrate']}, 'kind': 'oneshot'},
                        'web': {'exec': {'argv': ['web']}, 'dependencies': {'requires': requires}},
                    }}),
                )
                return DefaultConfigCompiler().compile([path])

        result = compile_web({
            'db': {'condition': 'ready', 'follow': ['restart', 'stop', 'stop']},
            'migrations': 'completed',
        })
        self.assertEqual(result.snapshot.config.units['web'].dependencies.requires, {
            'db': RequirementConfig(
                condition=DependencyCondition.READY,
                follow=(DependencyFollow.STOP, DependencyFollow.RESTART),
            ),
            'migrations': RequirementConfig(condition=DependencyCondition.COMPLETED),
        })

        # Saying nothing more than the condition is the same configuration however it is written.
        bare = compile_web({'db': 'ready'})
        self.assertEqual(compile_web({'db': {'condition': 'ready'}}).snapshot.digest, bare.snapshot.digest)
        self.assertEqual(
            compile_web({'db': {'condition': 'ready', 'follow': []}}).snapshot.digest,
            bare.snapshot.digest,
        )
        self.assertNotEqual(
            compile_web({'db': {'condition': 'ready', 'follow': ['stop']}}).snapshot.digest,
            bare.snapshot.digest,
        )

        for invalid in (
                {'db': {'follow': ['stop']}},
                {'db': {'condition': 'ready', 'follow': ['crash']}},
                {'db': {'condition': 'ready', 'follow': 'stop'}},
                {'db': {'condition': 'ready', 'folow': ['stop']}},
        ):
            self.assertEqual({item.code for item in compile_web(invalid).diagnostics}, {'invalid_shape'}, invalid)

    def test_health_probe_hosts_must_not_need_resolving(self) -> None:
        def codes(probe: dict) -> set:
            with tempfile.TemporaryDirectory() as temp_dir:
                path = _test_cfg_write(
                    os.path.join(temp_dir, 'config.json'),
                    json.dumps({'units': {'web': {
                        'exec': {'argv': ['web']},
                        'health': [dict(probe, name='ready', role='readiness')],
                    }}}),
                )
                return {item.code for item in DefaultConfigCompiler().compile([path]).diagnostics}

        for host in ('127.0.0.1', '10.1.2.3', '::1', 'localhost'):
            self.assertEqual(codes({'kind': 'tcp', 'host': host, 'port': 80}), set(), host)
        for url in ('http://127.0.0.1:8000/ready', 'http://[::1]:8000/ready', 'http://localhost/ready'):
            self.assertEqual(codes({'kind': 'http', 'url': url}), set(), url)

        for host in ('database.internal', 'example.com', '127.1', ''):
            self.assertEqual(codes({'kind': 'tcp', 'host': host, 'port': 80}), {'unresolved_health_host'}, host)
        for url in ('http://web.internal:8000/ready', 'http:///ready'):
            self.assertEqual(codes({'kind': 'http', 'url': url}), {'unresolved_health_host'}, url)

    def test_control_api_beyond_loopback_requires_an_explicit_opt_in(self) -> None:
        def codes(api: dict) -> set:
            with tempfile.TemporaryDirectory() as temp_dir:
                path = _test_cfg_write(os.path.join(temp_dir, 'config.json'), json.dumps({'api': api}))
                return {item.code for item in DefaultConfigCompiler().compile([path]).diagnostics}

        for host in ('127.0.0.1', '127.8.9.10', '::1', 'localhost'):
            self.assertEqual(codes({'tcp_host': host, 'tcp_port': 9001}), set(), host)

        # Wildcards, routable addresses, and anything that would have to be resolved to find out.
        for host in (
                '0.0.0.0',  # noqa: S104
                '::',
                '',
                '10.0.0.5',
                '192.168.1.20',
                '2001:db8::1',
                'supervisor.internal',
                '127.1',
        ):
            self.assertEqual(codes({'tcp_host': host, 'tcp_port': 9001}), {'remote_api_not_allowed'}, host)
            self.assertEqual(codes({'tcp_host': host, 'tcp_port': 9001, 'allow_remote': True}), set(), host)

        self.assertEqual(codes({'unix_socket': '/run/systevisor.sock'}), set())

    def test_automatic_child_log_directory_is_explicit_and_absolute(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            valid_path = _test_cfg_write(
                os.path.join(temp_dir, 'valid.json'),
                json.dumps({
                    'manager': {'child_log_directory': temp_dir},
                    'units': {
                        'worker': {
                            'exec': {'argv': ['worker']},
                            'stdio': {'stdout': {'mode': 'file'}},
                        },
                    },
                }),
            )
            invalid_path = _test_cfg_write(
                os.path.join(temp_dir, 'invalid.json'),
                json.dumps({
                    'manager': {'child_log_directory': 'relative'},
                    'units': {
                        'worker': {
                            'exec': {'argv': ['worker']},
                            'stdio': {'stdout': {'mode': 'file'}},
                        },
                    },
                }),
            )

            valid = DefaultConfigCompiler().compile([valid_path])
            invalid = DefaultConfigCompiler().compile([invalid_path])

        self.assertTrue(valid.is_valid, valid.diagnostics)
        self.assertIn('invalid_child_log_directory', {item.code for item in invalid.diagnostics})

    def test_signal_routes_are_named_catchable_and_do_not_override_manager_control(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = _test_cfg_write(
                os.path.join(temp_dir, 'config.json'),
                json.dumps({
                    'units': {
                        'worker': {
                            'exec': {'argv': ['worker']},
                            'stop': {'signal': 'not-a-signal'},
                            'signals': {
                                'forward': {
                                    'TERM': 'USR1',
                                    'KILL': 'USR2',
                                    'SIGUSR1': 'not-a-signal',
                                },
                            },
                        },
                    },
                }),
            )

            result = DefaultConfigCompiler().compile([path])

        codes = {item.code for item in result.diagnostics}
        self.assertIn('invalid_stop_signal', codes)
        self.assertIn('invalid_forward_signal', codes)
        self.assertIn('reserved_forward_signal', codes)

    def test_strict_type_validation_rejects_coercions_and_non_finite_floats(self) -> None:
        cases: ta.List[ta.Dict[str, ta.Any]] = [
            {'api': {'tcp_host': '0.0.0.0', 'tcp_port': 9001, 'allow_remote': 'false'}},  # noqa: S104
            {'units': {'w': {'exec': {'argv': '/bin/true'}}}},
            {'manager': {'umask': '077'}},
            {'units': {'w': {'exec': {'argv': ['/bin/true']}, 'replicas': True}}},
            {'units': {'w': {'exec': {'argv': ['/bin/true']}, 'restart': {'start_secs': float('nan')}}}},
            {'units': {'w': {'exec': {'argv': ['/bin/true']}, 'stop': {'timeout_secs': float('inf')}}}},
        ]
        compiler = DefaultConfigCompiler()
        for raw in cases:
            result = compiler.compile_raw(raw)
            self.assertFalse(result.is_valid, raw)
            self.assertEqual(result.diagnostics[0].stage, ConfigDiagnosticStage.UNMARSHAL, raw)
            self.assertEqual(result.diagnostics[0].code, 'invalid_shape', raw)

    def test_multi_dot_dotfile_uppercase_yaml_and_parse_edge_cases(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            _test_cfg_write(os.path.join(temp_dir, '00.manager.TOML'), '[manager]\nidentifier = "multi-dot"\n')
            _test_cfg_write(os.path.join(temp_dir, 'app.prod.YML'), 'units:\n  web:\n    exec:\n      argv: [web]\n')
            _test_cfg_write(os.path.join(temp_dir, '.extra.yaml'), '# comment-only yaml\n')
            ok = DefaultConfigCompiler().compile([temp_dir])
            self.assertTrue(ok.is_valid, ok.diagnostics)
            assert ok.snapshot is not None
            self.assertEqual(ok.snapshot.config.manager.identifier, 'multi-dot')
            self.assertIn('web', ok.snapshot.config.units)

            dup_json = _test_cfg_write(
                os.path.join(temp_dir, 'dup.json'),
                '{"units": {"a": {"exec": {"argv": ["x"]}}, "a": {"exec": {"argv": ["y"]}}}}',
            )
            dup_res = DefaultConfigCompiler().compile([dup_json])
            self.assertFalse(dup_res.is_valid)
            self.assertEqual(dup_res.diagnostics[0].stage, ConfigDiagnosticStage.PARSE)

            multi_yaml = _test_cfg_write(
                os.path.join(temp_dir, 'multi.yml'),
                'units:\n  a:\n    exec:\n      argv: [a]\n'
                '---\n'
                'units:\n  b:\n    exec:\n      argv: [b]\n',
            )
            multi_res = DefaultConfigCompiler().compile([multi_yaml])
            self.assertFalse(multi_res.is_valid)
            self.assertEqual(multi_res.diagnostics[0].stage, ConfigDiagnosticStage.PARSE)

    def test_malformed_ipv6_health_url_ports_and_non_signals(self) -> None:
        compiler = DefaultConfigCompiler()
        for bad_url in (
                'http://[::1/ready',
                'http://127.0.0.1:0/ready',
                'http://127.0.0.1:99999/ready',
                'http://127.0.0.1:abc/ready',
        ):
            res = compiler.compile_raw({
                'units': {
                    'w': {
                        'exec': {'argv': ['w']},
                        'health': [{'name': 'h', 'role': 'readiness', 'kind': 'http', 'url': bad_url}],
                    },
                },
            })
            self.assertFalse(res.is_valid, bad_url)
            self.assertTrue(
                bool({d.code for d in res.diagnostics} & {'invalid_health_url', 'invalid_health_port'}),
                (bad_url, res.diagnostics),
            )

        for non_sig in ('SIG_IGN', 'SIG_DFL', 'SIG_UNBLOCK', 'SIG_SETMASK'):
            res = compiler.compile_raw({
                'units': {'w': {'exec': {'argv': ['w']}, 'stop': {'signal': non_sig}}},
            })
            self.assertFalse(res.is_valid, non_sig)
            self.assertIn('invalid_stop_signal', {d.code for d in res.diagnostics}, non_sig)

        unmanaged = compiler.compile_raw({
            'units': {
                'w': {
                    'exec': {'argv': ['w']},
                    'stdio': {'stdout': {'mode': 'devnull'}},
                    'health': [{
                        'name': 'quiet',
                        'role': 'liveness',
                        'kind': 'log_activity',
                        'channel': 'stdout',
                        'max_quiet_secs': 5,
                    }],
                },
            },
        })
        self.assertFalse(unmanaged.is_valid)
        self.assertIn('unmanaged_health_log_channel', {d.code for d in unmanaged.diagnostics})

    def test_validation_diagnostics_include_source_provenance(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = _test_cfg_write(
                os.path.join(temp_dir, 'bad.yml'),
                'units:\n  web:\n    exec:\n      argv: []\n',
            )
            res = DefaultConfigCompiler().compile([path])
        self.assertFalse(res.is_valid)
        self.assertEqual(res.diagnostics[0].source, path)
