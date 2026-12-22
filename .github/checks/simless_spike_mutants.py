"""Temporary: inject synthetic faults on the runner and compare what each lane detects.

Edits only the runner's checkout. Remove before final delivery.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

import native
import simless_spike as spike

F, L = 'FavaUITests/FoundationUITests/', 'FavaUITests/RunLibraryUITests/'
REQUEST_ID = '                    .accessibilityIdentifier("request-access")\n'
MUTANTS = {
    'missing-distance-shown-as-zero': ([('Fava/RunLibraryPresentation.swift', 'guard let distance else { return "Distance unavailable" }', 'guard let distance else { return "0.00 km" }')],
        [L + 'testChronologicalRowsMissingZeroAndExactSelection']),
    'history-not-saved': ([('Fava/RunSnapshotStore.swift', '        try data.write(to: fileURL, options: [.atomic, .completeFileProtection])\n', '        _ = data\n')],
        [L + 'testSavedEmptyPendingAndRelaunchKeepPriorResultMeaning']),
    'actions-off-screen-at-large-text': ([('Fava/RootView.swift', '            ScrollView {\n', '            Group {\n'),
        ('Fava/RootView.swift', '                .frame(maxWidth: .infinity)\n            }\n', '                .frame(maxWidth: .infinity)\n                .fixedSize(horizontal: false, vertical: true)\n            }\n')],
        [F + 'testActionsReachableAtEveryDynamicTypeSize']),
    'state-lost-in-background': ([('Fava/RootView.swift', '    @State private var libraryVisible = false\n', '    @State private var libraryVisible = false\n    @State private var backgrounded = false\n'),
        ('Fava/RootView.swift', 'Text(access.state.message)', 'Text(backgrounded ? "Choose when to request workout access." : access.state.message)'),
        ('Fava/RootView.swift', '            if value == .active { access.updateAvailability() }', '            if value == .active { access.updateAvailability() } else if value == .background { backgrounded = true }')],
        [F + 'testActiveRequestDisablesActionAndBackgroundReturnPreservesNavigation']),
    'button-covered-by-clear-view': ([('Fava/RootView.swift', REQUEST_ID, REQUEST_ID + '                    .overlay { Color.clear.contentShape(Rectangle()).onTapGesture {}.accessibilityHidden(true) }\n')],
        [F + 'testCompletionIsNeutralAndRepeatable']),
    'selection-not-announced': ([('Fava/RunLibraryView.swift', '.accessibilityValue(selection.selectedID == run.id ? "Selected" : "Not selected")', '.accessibilityValue("Not selected")')],
        [L + 'testChronologicalRowsMissingZeroAndExactSelection']),
}


def apply(edits, root=Path('.')):
    for file, old, new in edits:
        path = root / file; text = path.read_text()
        if text.count(old) != 1: raise ValueError(f'{file}: anchor occurs {text.count(old)} times')
        path.write_text(text.replace(old, new))


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('lane', choices=['simless', 'native'])
    parser.add_argument('--simless'); parser.add_argument('--out', type=Path, default=Path('../out'))
    args = parser.parse_args(); args.out = args.out.resolve()
    lane = spike.Lane(f'{args.lane} fault detection', args.out); rows = []
    unit = spike.expected_tests(Path.cwd(), spike.UNIT)
    lane.report['compatibility_edits'] = spike.compatible(Path.cwd()) if args.lane == 'simless' else []
    if args.lane == 'simless':
        source = Path(args.simless).resolve(); tool = source / '.build/release/simless'
        for name, command in [('simless-build', ['swift', 'build', '-c', 'release', '--package-path', source]), ('init', [tool, 'init'])]:
            if lane.run(name, command)[0]: raise SystemExit(f'{name} failed')
    else:
        config = native.validate_config(json.loads(Path('.github/ios.json').read_text()), native.tracked())
        devices = json.loads(lane.run('devices', ['xcrun', 'simctl', 'list', 'devices', 'available', '-j'])[1])
        udid = native.select_device(devices, {d['udid'] for g in devices['devices'].values() for d in g}, 'iPhone')
        lane.run('boot', ['xcrun', 'simctl', 'bootstatus', udid, '-b'])
        common = ['xcodebuild', *config, '-configuration', 'Debug', '-derivedDataPath', 'artifacts/DerivedData', '-destination', f'platform=iOS Simulator,id={udid}', 'CODE_SIGNING_ALLOWED=NO', 'CODE_SIGNING_REQUIRED=NO']
    for name, (edits, targeted) in MUTANTS.items():
        subprocess.run(['git', 'checkout', '--', 'Fava'], check=True); apply(edits)
        if args.lane == 'simless':
            built = lane.run(f'{name}-up', [tool, 'up'])[0] == 0
            suites = spike.simless_suites(lane, tool, unit, set(targeted), name + '-', ('iphone',), targeted) if built else []
        else:
            built = lane.run(f'{name}-build', [*common, 'build-for-testing'])[0] == 0; suites = []
            if built:
                found = spike.native_results(lane.run(f'{name}-tests', [*common, f'-only-testing:{spike.UNIT}', *[f'-only-testing:{t}' for t in targeted], 'test-without-building'])[1])['tests']
                suites = [spike.evaluate(unit, {'tests': {k: v for k, v in found.items() if k.startswith(spike.UNIT + '/')}}),
                          spike.evaluate(set(targeted), {'tests': {k: v for k, v in found.items() if k.startswith(spike.UI + '/')}})]
                for kind, suite in zip(['unit', 'ui'], suites): lane.report['suites'][f'{name}-{kind}'] = suite
        failing = sorted(t for s in suites for t, p in s['problems'].items() if p['status'] in ('failed', 'crashed'))
        verdict = 'NOT BUILT' if not built else 'detected' if set(targeted) & set(failing) else 'MISSED by the targeted UI test'
        rows.append((name, verdict, failing))
    subprocess.run(['git', 'checkout', '--', 'Fava'], check=True)
    lane.report['faults'] = [{'fault': n, 'verdict': v, 'failing': f} for n, v, f in rows]
    if args.lane == 'simless': spike.collect(args.out)
    lane.finish()
    text = '\n'.join(['', '| Fault | Verdict | Failing tests |', '|---|---|---|'] + [f"| {n} | {v} | {', '.join(t.split('/')[-1] for t in f)} |" for n, v, f in rows]) + '\n'
    print(text)
    if path := os.environ.get('GITHUB_STEP_SUMMARY'): Path(path).open('a').write(text)
    if any(v != 'detected' for _, v, _ in rows): raise SystemExit(1)


if __name__ == '__main__': main()
