"""Run Fava's native harness and report results using the owner's GitHub App."""
import argparse
from base64 import urlsafe_b64encode
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from urllib.parse import quote

from mac_evidence import CHECK_NAME, FAMILIES, XCODE_VERSION, StaleEvidence, sha, validate_report
from mac_queue import drain, submit


REPO = 'clemarc/fava'
CHECKS = f'/repos/{REPO}/check-runs'
SUITES = {'Unit test bundle': 'unit', 'UI test bundle': 'ui'}


def simulator_result(bundle, family):
    devices = bundle['devices']
    if len(devices) != 1 or devices[0].get('platform') != 'iOS Simulator':
        raise ValueError('expected one iOS simulator destination')
    device = devices[0]
    if not device['modelName'].startswith(family + ' '):
        raise ValueError(f'expected a {family} simulator destination')
    counts = {'unit': 0, 'ui': 0}

    def visit(nodes, suite=None):
        for node in nodes:
            kind = node['nodeType']
            category = SUITES.get(kind, suite)
            if kind == 'Test Case':
                outcome = node.get('result')
                if outcome == 'Passed' and category in counts:
                    counts[category] += 1
                elif outcome not in {'Passed', 'Skipped'}:
                    raise ValueError(f'{family} has an unsuccessful test result')
            visit(node.get('children', []), category)

    visit(bundle['testNodes'])
    if min(counts.values()) < 1:
        raise ValueError(f'{family} needs passing unit and UI tests')
    return {'name': device['modelName'], 'os': device['osVersion'], **counts}


class GitHubApiError(ValueError):
    def __init__(self, method, status):
        super().__init__(f'GitHub API {method} failed with HTTP {status}')
        self.status = status


def api(method, route, *, token=None, payload=None):
    headers = {'User-Agent': 'Fava-Mac-reporter', 'Accept': 'application/vnd.github+json',
               'X-GitHub-Api-Version': '2022-11-28'}
    if token:
        headers['Authorization'] = f'Bearer {token}'
    if payload is not None:
        headers['Content-Type'] = 'application/json'
    connection = http.client.HTTPSConnection('api.github.com', timeout=30)
    try:
        connection.request(method, route, json.dumps(payload) if payload is not None else None, headers)
        response = connection.getresponse()
        if not 200 <= response.status < 300:
            raise GitHubApiError(method, response.status)
        return json.load(response)
    finally:
        connection.close()


def installation_token(app_id, installation_id, key):
    def encode(value):
        return urlsafe_b64encode(value).rstrip(b'=')

    now = int(time.time())
    header = encode(b'{"alg":"RS256","typ":"JWT"}')
    claims = encode(json.dumps({'iat': now - 60, 'exp': now + 540, 'iss': app_id}).encode())
    message = header + b'.' + claims
    signature = subprocess.run(
        ['/usr/bin/openssl', 'dgst', '-sha256', '-sign', str(key)],
        input=message, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True,
    ).stdout
    jwt = (message + b'.' + encode(signature)).decode()
    return api('POST', f'/app/installations/{installation_id}/access_tokens', token=jwt,
               payload={'repositories': ['fava'], 'permissions': {'checks': 'write'}})['token']


def check_publication(branch, head, base):
    try:
        tip = api('GET', f'/repos/{REPO}/git/ref/heads/{quote(branch, safe="/")}')['object']['sha']
    except GitHubApiError as error:
        if error.status == 404 and branch != 'main':
            raise StaleEvidence('the tested branch no longer exists') from error
        raise
    if tip != head:
        raise StaleEvidence('the requested SHA is no longer the published branch tip')
    commit = api('GET', f'/repos/{REPO}/commits/{head}')
    head_info = commit['commit']
    verification = head_info['verification']
    if verification.get('verified') is not True or verification.get('reason') != 'valid':
        raise ValueError('the published commit does not have a verified signature')
    if branch == 'main':
        if commit['parents'][0]['sha'] != base:
            raise StaleEvidence('fresh main evidence must bind to the first parent')
    elif api('GET', f'/repos/{REPO}/git/ref/heads/main')['object']['sha'] != base:
        raise StaleEvidence('the requested target is no longer current main')
    return head_info['tree']['sha']


def run_family(checkout, results_dir, family, env):
    artifacts = checkout / 'artifacts'
    family_dir = results_dir / family
    family_dir.mkdir()
    try:
        with (family_dir / 'harness.log').open('w') as log:
            subprocess.run(
                [sys.executable, '.github/checks/native.py', 'test', '--family', family],
                cwd=checkout, env=env, stdout=log, stderr=subprocess.STDOUT, check=True,
            )
        summary = json.loads((artifacts / 'test-summary.log').read_text())
        if summary.get('failedTests') != 0:
            raise ValueError(f'{family} test summary does not establish zero failures')
        bundle = subprocess.check_output(
            ['xcrun', 'xcresulttool', 'get', 'test-results', 'tests', '--path',
             str(artifacts / 'FavaTests.xcresult')], cwd=checkout, env=env,
        )
        return simulator_result(json.loads(bundle), family)
    finally:
        if artifacts.exists():
            for entry in artifacts.iterdir():
                if entry.suffix in {'.log', '.xcresult'}:
                    shutil.move(entry, family_dir / entry.name)
            shutil.rmtree(artifacts)


def toolchain(env):
    output = subprocess.check_output(['xcodebuild', '-version'], env=env, text=True)
    match = re.fullmatch(r'Xcode (\S+)\nBuild version ([A-Za-z0-9]+)\s*', output)
    if not match or match[1] != XCODE_VERSION:
        raise ValueError(f'select Xcode {XCODE_VERSION} with xcode-select or DEVELOPER_DIR')
    return match[1], match[2]


def checked_revision(args):
    if not sha(args.head) or not sha(args.base):
        raise ValueError('supply the full GitHub head and target SHAs')
    if not args.branch or subprocess.run(['git', 'check-ref-format', 'refs/heads/' + args.branch]).returncode:
        raise ValueError('supply a valid published branch name')
    return check_publication(args.branch, args.head, args.base)


def test_revision(args):
    if sys.platform != 'darwin':
        raise ValueError('the Mac reporter requires macOS')
    source = Path(subprocess.check_output(['git', 'rev-parse', '--show-toplevel'], text=True).strip()).resolve()
    env = {name: os.environ[name] for name in ('HOME', 'PATH', 'TMPDIR', 'USER', 'DEVELOPER_DIR')
           if name in os.environ}
    env.update({'LC_ALL': 'C', 'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': '/dev/null',
                'GIT_TERMINAL_PROMPT': '0', 'PYTHONDONTWRITEBYTECODE': '1'})
    xcode, build = toolchain(env)
    tree = checked_revision(args)
    results = args.results.expanduser().resolve()
    if results == source or source in results.parents:
        raise ValueError('store diagnostic bundles outside the checkout')
    results.mkdir(mode=0o700, parents=True, exist_ok=True)
    run_dir = Path(tempfile.mkdtemp(prefix=args.head[:12] + '-', dir=results))
    print(f'Local simulator diagnostics: {run_dir}', flush=True)

    with tempfile.TemporaryDirectory(prefix='checkout-', dir=run_dir) as temp:
        checkout = Path(temp) / 'fava'
        subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', 'clone', '--quiet',
                        '--no-local', '--no-checkout', str(source), str(checkout)], env=env, check=True)
        subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', 'checkout', '--quiet',
                        '--detach', args.head], cwd=checkout, env=env, check=True)
        actual_tree = subprocess.check_output(['git', 'rev-parse', 'HEAD^{tree}'],
                                              cwd=checkout, env=env, text=True).strip()
        if actual_tree != tree:
            raise ValueError('the clean checkout tree differs from the published commit')
        subprocess.run(['git', 'merge-base', '--is-ancestor', args.base, args.head],
                       cwd=checkout, env=env, check=True)

        devices = {family: run_family(checkout, run_dir, family, env) for family in FAMILIES}
        if checked_revision(args) != tree:
            raise ValueError('published tree changed during verification')
        report = {'version': 1, 'head': args.head, 'base': args.base, 'tree': tree,
                  'xcode': xcode, 'build': build, 'devices': devices}
        validate_report(report, args.head, args.base, tree)
        report_path = run_dir / 'report.json'
        report_path.write_text(json.dumps(report, indent=2) + '\n')
        print(f'Report ready for the owner to publish: {report_path}')
        if args.inbox:
            submit(args.inbox, args.branch, report)
            print('Queued the report for the background publisher.')


def publish_report(args):
    report = json.loads(args.report.read_text())
    tree = report.get('tree') if isinstance(report, dict) else None
    validate_report(report, args.head, args.base, tree)
    source = Path(subprocess.check_output(['git', 'rev-parse', '--show-toplevel'], text=True).strip()).resolve()
    print('Published:', publish_evidence(args.branch, report, source))


def publish_evidence(branch, report, source=None):
    tree = checked_revision(argparse.Namespace(branch=branch, head=report['head'], base=report['base']))
    validate_report(report, report['head'], report['base'], tree)
    xcode, build, devices = report['xcode'], report['build'], report['devices']
    app_id = os.environ['FAVA_MAC_CHECK_APP_ID']
    installation_id = os.environ['FAVA_MAC_CHECK_INSTALLATION_ID']
    if any(not re.fullmatch(r'[1-9][0-9]*', value) for value in (app_id, installation_id)):
        raise ValueError('configure numeric GitHub App and installation IDs')
    key = Path(os.environ['FAVA_MAC_CHECK_KEY_FILE']).expanduser().resolve()
    key_stat = key.stat()
    if (source in key.parents or not stat.S_ISREG(key_stat.st_mode)
            or key_stat.st_uid != os.getuid() or stat.S_IMODE(key_stat.st_mode) & 0o077):
        raise ValueError('use an owner-only App key file outside the checkout')

    completed = api('POST', CHECKS, token=installation_token(app_id, installation_id, key), payload={
        'name': CHECK_NAME, 'head_sha': report['head'], 'status': 'completed', 'conclusion': 'success',
        'output': {'title': 'iPhone and iPad simulator tests passed',
                   'summary': f'Xcode {xcode} ({build}). ' + '; '.join(
                       f"{d['name']} iOS {d['os']}: {d['unit']} unit, {d['ui']} UI"
                       for d in devices.values()),
                   'text': json.dumps(report)},
    })
    if (completed.get('status') != 'completed' or completed.get('conclusion') != 'success'
            or completed.get('head_sha') != report['head'] or (completed.get('app') or {}).get('id') != int(app_id)):
        raise ValueError('GitHub did not confirm the completed App check')
    return completed['html_url']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest='command', required=True)
    test = subcommands.add_parser('test', help='run both simulators without the App key')
    publish = subcommands.add_parser('publish', help='publish reviewed evidence using the App key')
    background = subcommands.add_parser('publish-pending', help='publish reports queued by the simulator account')
    for command in (test, publish):
        command.add_argument('--branch', required=True)
        command.add_argument('--head', required=True)
        command.add_argument('--base', required=True)
    test.add_argument('--results', type=Path, required=True)
    test.add_argument('--inbox', type=Path)
    publish.add_argument('--report', type=Path, required=True)
    background.add_argument('--inbox', type=Path, required=True)
    background.add_argument('--state', type=Path, required=True)
    background.add_argument('--runner-uid', type=int, required=True)
    args = parser.parse_args()
    try:
        if args.command == 'test':
            test_revision(args)
        elif args.command == 'publish':
            publish_report(args)
        else:
            drain(args.inbox, args.state, args.runner_uid, publish_evidence)
    except KeyError as error:
        raise SystemExit(f'Missing required configuration or result field {error}') from None
    except (ValueError, OSError, subprocess.CalledProcessError, http.client.HTTPException) as error:
        raise SystemExit(f'Mac verification failed: {error}') from None
    except KeyboardInterrupt:
        raise SystemExit('Mac verification cancelled') from None


if __name__ == '__main__':
    main()
