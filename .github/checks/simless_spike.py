"""Experimental: run Fava's real unit and UI tests through Simless and report truthfully.

Not a required check. Results and limits: docs/process/simless-ci-evaluation.md
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

UNIT, UI = 'FavaTests', 'FavaUITests'
STATUSES = ['passed', 'failed', 'crashed', 'flaky', 'skipped', 'excluded', 'simulator-only', 'not-built', 'not-run', 'missing']
FAILURE = re.compile(rf'^\s+(CRASHED: )?{UNIT[:-5]}(UI)?Tests/\S+: |(^|: )error: ')


def expected_tests(root, target):
    found = set()
    for path in sorted((root / target).glob('**/*.swift')):
        current = None
        for line in path.read_text().splitlines():
            if match := re.search(r'\bclass (\w+)\s*:\s*XCTestCase\b', line): current = match[1]
            if current and (match := re.match(r'\s*(?:@\w+\s+)*func (test\w*)\(\s*\)', line)): found.add(f'{target}/{current}/{match[1]}')
    if not found: raise ValueError(f'no test methods found in {target}')
    return found


def evaluate(expected, result):
    """Succeed only when every expected test ran once and passed first time."""
    tests = {name.removesuffix('()'): value for name, value in ((result or {}).get('tests') or {}).items()}
    counts = dict.fromkeys(STATUSES, 0); problems = {}
    for name in sorted(expected):
        entry = tests.get(name, {'status': 'missing'}); status = entry.get('status', 'missing')
        counts[status] = counts.get(status, 0) + 1
        if status != 'passed': problems[name] = {'status': status, 'detail': entry.get('issues') or entry.get('reason') or ''}
    unexpected = sorted(set(tests) - expected)
    executed = sum(counts[s] for s in ['passed', 'failed', 'crashed', 'flaky'])
    return {'ok': bool(expected) and not problems and not unexpected, 'expected': len(expected), 'executed': executed,
            'counts': counts, 'problems': problems, 'unexpected': unexpected, 'error': (result or {}).get('error'),
            'seconds': {name: tests[name].get('seconds') for name in sorted(expected & set(tests))}}


def is_failure(line): return bool(FAILURE.search(line))


def summary(report):
    lines = [f"## {report['lane']}: {'PASSED' if report['ok'] else 'FAILED'} (experimental, not a required check)", '',
             '| Suite | Expected | Executed | ' + ' | '.join(STATUSES) + ' |', '|---' * (len(STATUSES) + 3) + '|']
    for name, suite in report['suites'].items():
        lines.append(f"| {name} | {suite['expected']} | {suite['executed']} | " + ' | '.join(str(suite['counts'][s]) for s in STATUSES) + ' |')
    lines += ['', '| Phase | Seconds | Exit |', '|---|---|---|']
    lines += [f"| {p['name']} | {p['seconds']} | {p['exit']} |" for p in report['phases']]
    lines += ['', f"Cold script time {report['cold_seconds']} s. First failure seen after {report['first_failure_seconds']} s."]
    lines += [f'- Compatibility edit on the runner: {edit}' for edit in report.get('compatibility_edits', [])]
    for name, suite in report['suites'].items():
        for test, problem in suite['problems'].items(): lines.append(f"- {name}: `{test}` {problem['status']} {str(problem['detail'])[:300]}")
        for test in suite['unexpected']: lines.append(f'- {name}: `{test}` ran but is not in the sources')
    return '\n'.join(lines) + '\n'


def compatible(root):
    """Simless 0.8.0 rejects nonisolated test classes that Xcode accepts.

    Annotate them on the runner's checkout only. Test bodies and assertions stay as they are.
    """
    edited = []
    for path in sorted((root / UI).glob('**/*.swift')):
        text = path.read_text(); new = re.sub(r'(?m)^(final class \w+\s*:\s*XCTestCase\b)', r'@MainActor \1', text)
        if new != text: path.write_text(new); edited.append(f'{path.relative_to(root)}: @MainActor on the test class')
    return edited


class Lane:
    def __init__(self, name, out):
        self.out = out; out.mkdir(parents=True, exist_ok=True)
        self.start = time.monotonic()
        self.report = {'lane': name, 'suites': {}, 'phases': [], 'first_failure_seconds': None, 'cold_seconds': None, 'ok': False}

    def run(self, name, command, cwd=None):
        print(f'\n== {name}: {" ".join(map(str, command))}', flush=True)
        begun = time.monotonic(); log = self.out / f'{name}.log'
        with log.open('w') as stream:
            process = subprocess.Popen(list(map(str, command)), cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace')
            for line in process.stdout:
                stream.write(line); print(line, end='', flush=True)
                if self.report['first_failure_seconds'] is None and is_failure(line):
                    self.report['first_failure_seconds'] = round(time.monotonic() - self.start, 1)
        code = process.wait()
        self.report['phases'].append({'name': name, 'seconds': round(time.monotonic() - begun, 1), 'exit': code})
        return code, log.read_text()

    def finish(self):
        self.report['cold_seconds'] = round(time.monotonic() - self.start, 1)
        self.report['ok'] = bool(self.report['suites']) and all(s['ok'] for s in self.report['suites'].values())
        (self.out / 'report.json').write_text(json.dumps(self.report, indent=2, sort_keys=True))
        text = summary(self.report); print(text)
        if path := os.environ.get('GITHUB_STEP_SUMMARY'):
            with open(path, 'a') as stream: stream.write(text)
        return self.report['ok']


def simless_result(name, out, copy):
    """Newest results file. simless overwrites it with ok:false when a run starts."""
    found = sorted(Path.home().glob(f'Library/Caches/simless/work/*/{name}'), key=lambda p: p.stat().st_mtime)
    if not found: return None
    shutil.copy(found[-1], out / copy)
    return json.loads(found[-1].read_text())


def clear_results():
    for path in Path.home().glob('Library/Caches/simless/work/*/*test-results*.json'): path.unlink()


def simless_suites(lane, tool, unit, ui):
    clear_results()
    code, _ = lane.run('unit', [tool, 'test', 'all', '--timeout', '120'])
    lane.report['suites']['unit'] = close(evaluate(unit, simless_result('test-results.json', lane.out, 'unit.json')), code)
    for family in ['iphone', 'ipad']:
        clear_results()
        code, _ = lane.run(f'ui-{family}', [tool, 'test', 'ui', '--device', family, '--timeout', '300'])
        lane.report['suites'][f'ui-{family}'] = close(evaluate(ui, simless_result('ui-test-results.json', lane.out, f'ui-{family}.json')), code)


def close(suite, code):
    """A failing tool never passes, whatever its results file says."""
    if code: suite['ok'] = False
    return suite


def collect(out):
    for path in Path.home().glob('Library/Caches/simless/work/*'):
        for item in [*path.glob('*.log'), *path.glob('ui-artifacts*')]:
            target = out / 'simless' / item.name
            target.parent.mkdir(parents=True, exist_ok=True)
            if item.is_dir(): shutil.copytree(item, target, dirs_exist_ok=True)
            else: shutil.copy(item, target)
    for path in Path.home().glob('Library/Caches/simless/slots/*/host.log'):
        target = out / 'simless' / f'{path.parent.name}-host.log'; target.parent.mkdir(parents=True, exist_ok=True); shutil.copy(path, target)


def run_lane(args):
    lane = Lane('simless', args.out); root = Path.cwd()
    source = Path(args.simless).resolve(); tool = source / '.build/release/simless'
    head = subprocess.check_output(['git', '-C', source, 'rev-parse', 'HEAD'], text=True).strip()
    if head != args.revision: raise ValueError(f'simless checkout is {head}, expected the reviewed {args.revision}')
    unit, ui = expected_tests(root, UNIT), expected_tests(root, UI)
    lane.report['compatibility_edits'] = compatible(root)
    try:
        for name, command in [('versions', ['xcodebuild', '-version']), ('simless-build', ['swift', 'build', '-c', 'release', '--package-path', source]),
                              ('init', [tool, 'init']), ('up', [tool, 'up'])]:
            if lane.run(name, command)[0]: raise ValueError(f'{name} failed; no Fava test ran')
        simless_suites(lane, tool, unit, ui)
    finally:
        collect(args.out); ok = lane.finish()
    return ok


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--simless', required=True); parser.add_argument('--revision', required=True)
    parser.add_argument('--out', type=Path, default=Path('../out'))
    args = parser.parse_args(); args.out = args.out.resolve()
    if sys.platform != 'darwin': raise SystemExit('ERROR: needs an Apple Silicon macOS runner; nothing ran')
    try: ok = run_lane(args)
    except (ValueError, OSError, subprocess.CalledProcessError) as error: print('ERROR:', error, file=sys.stderr); ok = False
    if not ok: raise SystemExit(1)


if __name__ == '__main__': main()
