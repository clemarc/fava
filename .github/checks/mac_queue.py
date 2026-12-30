"""Pass a completed simulator report to a credential-isolated local publisher."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import tempfile

from mac_evidence import StaleEvidence, sha, validate_report


MAX_REQUEST_BYTES = 16_384
BRANCH = re.compile(r'(?:main|[A-Za-z0-9][A-Za-z0-9._/-]{0,199})')


def report_identity(branch, report):
    if not isinstance(branch, str) or not BRANCH.fullmatch(branch):
        raise ValueError('invalid published branch name')
    if not isinstance(report, dict) or not all(sha(report.get(field)) for field in ('head', 'base', 'tree')):
        raise ValueError('invalid simulator report revision')
    validate_report(report, report['head'], report['base'], report['tree'])
    return report['head']


def submit(inbox, branch, report):
    head = report_identity(branch, report)
    data = json.dumps({'branch': branch, 'report': report}).encode()
    if len(data) > MAX_REQUEST_BYTES:
        raise ValueError('simulator report exceeds the queue size limit')
    with tempfile.NamedTemporaryFile(dir=inbox, prefix='.submit-', delete=False) as pending:
        temp = Path(pending.name)
        try:
            pending.write(data)
            pending.flush()
            os.fchmod(pending.fileno(), 0o640)
            temp.replace(inbox / f'{head}.json')
        finally:
            temp.unlink(missing_ok=True)


def read_request(path, runner_uid):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as source:
        info = os.fstat(source.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != runner_uid:
            raise ValueError('queue request must be a regular file owned by the simulator account')
        data = source.read(MAX_REQUEST_BYTES + 1)
    if len(data) > MAX_REQUEST_BYTES:
        raise ValueError('queue request exceeds the size limit')
    request = json.loads(data)
    branch, report = request['branch'], request['report']
    if report_identity(branch, report) != path.stem:
        raise ValueError('queue filename differs from the tested head')
    return branch, report


def drain(inbox, state, runner_uid, publish):
    for path in sorted(inbox.glob('*.json')):
        if not sha(path.stem):
            continue
        try:
            branch, report = read_request(path, runner_uid)
            receipt = state / f"{report['head']}-{report['base']}.json"
            branch_id = sha256(branch.encode()).hexdigest()
            stale = state / f'{receipt.stem}-{branch_id}.stale'
            if receipt.exists() or stale.exists():
                continue
            try:
                check_url = publish(branch, report)
            except StaleEvidence as error:
                stale.write_text(f'{branch}: {error}\n')
                print(f'Publisher retired {path.name}: {error}', flush=True)
                continue
            receipt.write_text(json.dumps({'branch': branch, 'check': check_url}) + '\n')
        except (ValueError, OSError, KeyError, TypeError) as error:
            print(f'Publisher skipped {path.name}: {error}', flush=True)
