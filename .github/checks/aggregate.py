"""Fail closed on cancelled, missing or unexpected mandatory job outcomes."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess

from mac_evidence import CHECK_NAME, require_check, sha, trusted_checks


def validate(sdd, tooling, changes, native, state):
    if (sdd, tooling, changes) != ('success', 'success', 'success'):
        return False
    if state == 'required':
        return native == 'success'
    return state in {'onboarding', 'documentation', 'sdd-only'} and native == 'skipped'


def gh_api(path, *, pages=False, fields=()):
    command = ['gh', 'api', '--method', 'GET', path]
    if pages:
        command += ['--paginate', '--slurp', '-f', 'per_page=100']
    for field in fields:
        command += ['-f', field]
    return json.loads(subprocess.check_output(command, text=True))


def tested_revision(repo, head, base, pulls, commit):
    merged = commit(repo, head)
    parents = [entry['sha'] for entry in merged['parents']]
    if len(parents) != 2 or parents[0] != base:
        return None
    tested = parents[1]
    for pull in pulls:
        if (pull.get('merged_at') and pull.get('merge_commit_sha') == head
                and pull['head']['sha'] == tested
                and (pull['head'].get('repo') or {}).get('full_name') == repo
                and pull['base']['repo']['full_name'] == repo and pull['base']['ref'] == 'main'):
            if commit(repo, tested)['commit']['tree']['sha'] == merged['commit']['tree']['sha']:
                return tested
    return None


def collect_mac_inputs(app_id):
    if not re.fullmatch(r'[1-9][0-9]*', app_id):
        raise ValueError('configure FAVA_MAC_CHECK_APP_ID with the dedicated GitHub App ID')
    app_id = int(app_id)
    repo = os.environ['GITHUB_REPOSITORY']
    event_name = os.environ['GITHUB_EVENT_NAME']
    event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    tree = subprocess.check_output(['git', 'rev-parse', 'HEAD^{tree}'], text=True).strip()

    def commit(repository, revision):
        return gh_api(f'repos/{repository}/commits/{revision}')

    def checks(revision):
        pages = gh_api(
            f'repos/{repo}/commits/{revision}/check-runs', pages=True,
            fields=(f'app_id={app_id}', f'check_name={CHECK_NAME}', 'filter=all'),
        )
        return [run for page in pages for run in page['check_runs']]

    if event_name == 'pull_request':
        pull = gh_api(f"repos/{repo}/pulls/{int(event['number'])}")
        if (pull['state'] != 'open' or pull['head']['sha'] != head
                or (pull['head'].get('repo') or {}).get('full_name') != repo
                or pull['base']['ref'] != 'main' or pull['base']['repo']['full_name'] != repo):
            raise ValueError('Mac evidence requires the current same-repository PR head targeting main')
        base = gh_api(f'repos/{repo}/git/ref/heads/main')['object']['sha']
        if not sha(base) or subprocess.run(['git', 'merge-base', '--is-ancestor', base, head]).returncode:
            raise ValueError('PR head must include current main before Mac verification')
        runs = checks(head)
        if gh_api(f'repos/{repo}/git/ref/heads/main')['object']['sha'] != base:
            raise ValueError('main advanced during Mac evidence verification')
        return runs, app_id, head, base, tree

    if event_name not in {'push', 'workflow_dispatch'} or os.environ['GITHUB_REF'] != 'refs/heads/main':
        raise ValueError('Mac evidence requires a main push, main dispatch or pull request')
    base = event.get('before')
    if event_name == 'workflow_dispatch':
        base = commit(repo, head)['parents'][0]['sha']
    if not sha(base) or base == '0' * 40:
        raise ValueError('main verification needs a previous target revision')
    runs = checks(head)
    if trusted_checks(runs, app_id, head):
        return runs, app_id, head, base, tree
    pages = gh_api(f'repos/{repo}/commits/{head}/pulls', pages=True)
    tested = tested_revision(repo, head, base, [pr for page in pages for pr in page], commit)
    if tested is None:
        raise ValueError('no matching merged PR tree; fresh Mac results required for main')
    return checks(tested), app_id, tested, base, tree


def evaluate(outcomes, mac_inputs=None):
    if outcomes['state'] == 'required' and mac_inputs is not None:
        report = require_check(*mac_inputs())
        print('Verified simulator evidence:', json.dumps(report, sort_keys=True))
    if not validate(**outcomes):
        raise ValueError('inspect failed/cancelled/missing jobs or native applicability')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ['sdd', 'tooling', 'changes', 'native', 'state']:
        parser.add_argument('--' + key, required=True)
    parser.add_argument('--mac-app-id')
    args = vars(parser.parse_args())
    app_id = args.pop('mac_app_id')
    print('Required job outcomes:', args, flush=True)
    try:
        evaluate(args, None if app_id is None else lambda: collect_mac_inputs(app_id))
    except (ValueError, TypeError, AttributeError, KeyError, IndexError, OSError, subprocess.CalledProcessError) as error:
        raise SystemExit(f'Required CI failed: {error}') from None
    print('Applicable CI gates passed. A skipped native job provides no build/test evidence.')


if __name__ == '__main__':
    main()
