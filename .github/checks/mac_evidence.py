"""Contract shared by the Mac reporter and the required CI gate."""
import json
import re

CHECK_NAME = 'Fava Mac simulators'
XCODE_VERSION = '26.6'
FAMILIES = ('iPhone', 'iPad')


class StaleEvidence(ValueError):
    """GitHub confirmed that the reported revision or target has moved."""


def sha(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{40}', value) is not None


def validate_report(report, head, base, tree):
    if not isinstance(report, dict) or type(report.get('version')) is not int or report['version'] != 1:
        raise ValueError('unsupported Mac evidence format')
    if set(report) != {'version', 'head', 'base', 'tree', 'xcode', 'build', 'devices'}:
        raise ValueError('incomplete or unexpected Mac evidence fields')
    if (report.get('head'), report.get('base'), report.get('tree')) != (head, base, tree):
        raise ValueError('Mac evidence is for a different head, target or tree')
    build = report.get('build')
    if report.get('xcode') != XCODE_VERSION or not isinstance(build, str) or not re.fullmatch(r'[A-Za-z0-9]+', build):
        raise ValueError('Mac evidence needs the pinned Xcode version and build')
    devices = report.get('devices')
    if not isinstance(devices, dict) or set(devices) != set(FAMILIES):
        raise ValueError('Mac evidence needs both simulator families')
    for family in FAMILIES:
        result = devices[family]
        if not isinstance(result, dict) or set(result) != {'name', 'os', 'unit', 'ui'}:
            raise ValueError(f'incomplete {family} results')
        name, os_version = result.get('name'), result.get('os')
        if (not isinstance(name, str) or not name.startswith(family + ' ')
                or not re.fullmatch(r'[A-Za-z0-9 ().-]+', name)
                or not isinstance(os_version, str) or not re.fullmatch(r'\d+(?:\.\d+)+', os_version)):
            raise ValueError(f'invalid {family} simulator destination')
        for suite in ('unit', 'ui'):
            count = result.get(suite)
            if type(count) is not int or count < 1:
                raise ValueError(f'{family} needs passing {suite} tests')


def trusted_checks(runs, app_id, head):
    return [
        run for run in runs
        if run.get('name') == CHECK_NAME and run.get('head_sha') == head
        and (run.get('app') or {}).get('id') == app_id
    ]


def require_check(runs, app_id, head, base, tree):
    trusted = trusted_checks(runs, app_id, head)
    if not trusted:
        raise ValueError('Mac evidence is missing from the designated GitHub App')
    latest = max(trusted, key=lambda run: run['id'])
    if latest.get('status') != 'completed' or latest.get('conclusion') != 'success':
        raise ValueError('latest Mac verification did not complete successfully')
    raw = (latest.get('output') or {}).get('text')
    if not isinstance(raw, str):
        raise ValueError('Mac evidence is missing its report')
    report = json.loads(raw)
    validate_report(report, head, base, tree)
    return report
