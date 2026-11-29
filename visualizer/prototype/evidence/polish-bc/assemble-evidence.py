"""Retain source-pinned B/C receipts and selected original media after qualification.

Run on the capture Mac from the repository. This packages evidence; it does not
assign visual quality or run an alternative screenshot harness.
"""
import gzip
import hashlib
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
DEST = Path(__file__).resolve().parent
RAW = Path('/Users/rickkaplan/agent-visualizer-visual-audits/20261129-polish-bc-final')
STUDY = RAW.parent/'20261129-polish-bc-paper'
BASE = '84c62e1db61b2fe5ac478c86b396002331c5f73c'
PRODUCTION = 'e1e17ee0df071a55c2392aa8092db85de3897df5'
QA = '70d9266d1b762c7bb0d256bf4d1c4b018526b4a2'
PERFORMANCE_QA = 'cd096526c2342b7c8f4eb9cdb48a16861433705c'
CAST = ('pixel', 'nexus', 'atlas', 'aureus')


def sha(data):
    return hashlib.sha256(data).hexdigest()
def read(path):
    return json.loads(path.read_text())
def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2)+'\n')
def copy(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    digest = sha(source.read_bytes())
    if destination.exists() and sha(destination.read_bytes()) != digest:
        raise RuntimeError('Refusing to replace different evidence: '+str(destination))
    shutil.copy2(source, destination)
    assert digest == sha(destination.read_bytes()), str(destination)
    return digest


def by_case(rows):
    result = {(row['character'], row['action']): row for row in rows}
    assert len(result) == len(rows), 'Duplicate cast/action in case index'
    return result

runs = {}
performance_root = RAW/'performance-v2'
for group, root, commit, command_count in [
    ('regression', RAW/'regression', QA, 9),
    ('visual', RAW/'visual', QA, 6),
    ('native', RAW/'native', QA, 4),
    ('performance', performance_root, PERFORMANCE_QA, 1),
]:
    p = root/(group+'-run.json')
    d = read(p)
    assert d['completed'] and d['group'] == group and d['sourceCommit'] == commit, (group, d.get('failure'))
    assert d['sourceBefore'] == d['sourceAfter'] and d['harnessBefore'] == d['harnessAfter']
    assert len(d['commands']) == command_count and all(c['exitCode'] == 0 for c in d['commands'])
    runs[group] = d
    copy(p, DEST/'receipts'/p.name)

audits = {}
image_checks = []
indexed = {}
for label, expected_count in [('full-cast', 84), ('recurring', 8)]:
    root = RAW/'visual'/label
    audit = read(root/'audit.json')
    assert audit['completed'] and not audit['errors'] and audit['strictDepth'], label
    assert audit['commit'] == QA and audit['expectedCases'] == expected_count, label
    cases = by_case(audit['cases'])
    sheets = by_case(read(root/'sheet-index.json'))
    triage = by_case(read(root/'triage.json'))
    receipts = {tuple(p.relative_to(root).parts[:2]): p for p in root.glob('*/*/receipt.json')}
    assert set(cases) == set(sheets) == set(triage) == set(receipts), label
    assert len(cases) == expected_count and {cast for cast, _ in cases} == set(CAST), label
    audits[label] = audit
    for (cast, action), case in cases.items():
        p = receipts[cast, action]
        d = read(p)
        assert (d['character'], d['action']) == (cast, action), p
        if action == 'idle':
            assert 'traceSamples' not in case and 'traceSamples' not in d, p
        else:
            assert d['traceSamples'] == case['traceSamples'], p
        assert {row['frames'] for row in (case, sheets[cast, action], triage[cast, action])} == {len(d['frames'])}, p
        assert all(row['location'] == f'{cast}/{action}' for row in (sheets[cast, action], triage[cast, action])), p
        assert len({f['file'] for f in d['frames']}) == len(d['frames']), p
        indexed[(label, cast, action)] = (p.parent, d)
        for f in d['frames']:
            original = p.parent/f['file']
            assert sha(original.read_bytes()) == f['sha256'], str(original)
            image_checks.append(str(original.relative_to(RAW)))
    for filename in ['audit.json', 'sheet-index.json', 'triage.json']:
        copy(root/filename, DEST/'receipts'/label/filename)

for p in sorted((RAW/'regression').rglob('*.json')):
    copy(p, DEST/'receipts'/p.relative_to(RAW))
for group in ['regression', 'visual', 'native']:
    for p in sorted((RAW/group).glob('*.log')):
        copy(p, DEST/'receipts'/p.relative_to(RAW))

ui_root = RAW/'regression-ui'
ui_receipt = read(ui_root/'receipt.json')
assert ui_receipt['completed'] and not ui_receipt['errors'] and ui_receipt['productionCommit'] == PRODUCTION
assert ui_receipt['head'] == PERFORMANCE_QA
assert set(ui_receipt['checks']) == {'cinema', 'picker', 'duck-squeak', 'cart-double-take', 'importedLedger', 'sandbox'}
assert all(ui_receipt['servedSourceHashes'][name] == digest for name, digest in ui_receipt['runtime'].items())
ui_script = 'visualizer/prototype/evidence/polish-bc/ui-boundaries.mjs'
assert sha((REPO/ui_script).read_bytes()) == ui_receipt['harness'][ui_script]
copy(ui_root/'receipt.json', DEST/'receipts/regression-ui/receipt.json')
ui_failed = ui_root/'failed-receipt.json'
if ui_failed.exists():
    assert not read(ui_failed)['completed']
    copy(ui_failed, DEST/'receipts/failed-attempts/regression-ui-v1/receipt.json')

native_root = RAW/'native'
native_stories = read(native_root/'c-native/native-stories.json')
native_paper = read(native_root/'paper-native/native-paper.json')
native_ceiling = read(native_root/'ceiling-native/native-ceiling.json')
native_b = read(native_root/'b-native/native-audio.json')
encoded_audio = read(native_root/'c-native/encoded-audio-verification.json')
native_origins = {}
for group, receipt, count, fields in [
    ('c-native', native_stories, 8, ('video', 'encodedAudio')),
    ('paper-native', native_paper, 2, ('video', 'trace')),
    ('ceiling-native', native_ceiling, 4, ('video', 'image')),
]:
    assert receipt['completed'] and not receipt['errors'] and len(receipt['cases']) == count, group
    assert receipt.get('commit', receipt.get('sourceCommit')) == QA, group
    for case in receipt['cases']:
        for field in fields:
            record = case[field]
            target = Path('native')/group/record['file']
            assert target not in native_origins, target
            native_origins[target] = record['sha256']

audio_files = {case['encodedAudio']['file']: case['encodedAudio']['sha256'] for case in native_stories['cases']}
assert encoded_audio['sourceCommit'] == QA and len(encoded_audio['rows']) == len(audio_files) == 8
assert {row['file']: row['sha256'] for row in encoded_audio['rows']} == audio_files
assert all(row['codec'] == 'Opus in WebM' and row['sampleRate'] == 48000
           and row['channels'] == 2 and row['nonSilent'] > 0 for row in encoded_audio['rows'])
assert not native_b['errors'] and len(native_b['cases']) == 3
assert {case['kind'] for case in native_b['cases']} == {'passer', 'cleaner', 'delivery-cart'}
native_b_videos = [Path('native/b-native')/(case['kind']+'-native.webm') for case in native_b['cases']]
assert all((RAW/path).is_file() for path in native_b_videos)

native_verified = []
native_copies_without_origin_hash = []
for p in sorted((RAW/'native').rglob('*')):
    if p.is_file() and p.suffix in ['.json', '.webm', '.jpg']:
        relative = p.relative_to(RAW)
        origin = native_origins.get(relative)
        if origin:
            assert sha(p.read_bytes()) == origin, relative
        digest = copy(p, DEST/relative)
        if origin:
            native_verified.append({'file':str(relative), 'sha256':digest})
        elif p.suffix in ['.webm', '.jpg']:
            native_copies_without_origin_hash.append({'file':str(relative), 'sha256':digest})
assert {Path(row['file']) for row in native_verified} == set(native_origins)
for p in sorted(performance_root.rglob('*')):
    if p.is_file() and p.suffix in ['.json', '.log']:
        copy(p, DEST/'receipts/performance'/p.relative_to(performance_root))
performance_failed = RAW/'performance'
failed_receipt = read(performance_failed/'performance-run.json')
assert not failed_receipt['completed'] and failed_receipt['sourceCommit'] == QA
assert any(c['exitCode'] != 0 for c in failed_receipt['commands'])
for p in sorted(performance_failed.rglob('*')):
    if p.is_file() and p.suffix in ['.json', '.log']:
        copy(p, DEST/'receipts/failed-attempts/performance-v1'/p.relative_to(performance_failed))

# Each selected frame retains its untouched full-scene original and source receipt.
selection = []
def retain_frame(label, cast, action, folder, frame):
    target = Path('selected')/label/cast/action/frame['file']
    assert copy(folder/frame['file'], DEST/target) == frame['sha256'], target
    selection.append({'file':str(target), 'raw':str((folder/frame['file']).relative_to(RAW)),
                      'receipt':str((folder/'receipt.json').relative_to(RAW)),
                      'phase':frame['phase'], 'time':frame['time'], 'reasons':frame['reasons'],
                      'character':cast, 'action':action, 'sha256':frame['sha256']})


def select(label, cast, action, phase):
    folder, d = indexed[(label, cast, action)]
    candidates = [f for f in d['frames'] if f['phase'] == phase]
    assert candidates, (label, cast, action, phase)
    retain_frame(label, cast, action, folder, candidates[len(candidates)//2])


mechanical_pairs = {
    'pixel': {'work-dispatch': (('0728', '0729'), ('1060', '1061')),
              'work-split': (('0876', '0877'), ('1166', '1167'), ('1279', '1280'))},
    'nexus': {'work-dispatch': (('0728', '0729'), ('1060', '1061')),
              'work-split': (('0876', '0877'), ('1166', '1167'), ('1279', '1280'))},
    'atlas': {'work-dispatch': (('0693', '0694'), ('1040', '1041')),
              'work-split': (('0853', '0854'), ('1143', '1144'), ('1271', '1272'))},
    'aureus': {'work-dispatch': (('0693', '0694'), ('1025', '1026')),
               'work-split': (('0841', '0842'), ('1131', '1132'), ('1244', '1245'))},
}
for cast in CAST:
    for label, suffix in [('full-cast',''), ('recurring','-v1')]:
        for phase in ['squeeze', 'check-room', 'put-away']:
            select(label, cast, 'decor-duck-squeak'+suffix, phase)
        for phase in ['stop', 'reverse', 'settle']:
            select(label, cast, 'decor-cart-double-take'+suffix, phase)
    select('full-cast', cast, 'work-local', 'Lifting and reading the assignment')
    select('full-cast', cast, 'work-local', 'Lowering the sheet onto the work mat')
    for action, pairs in mechanical_pairs[cast].items():
        folder, receipt = indexed['full-cast', cast, action]
        frames = {frame['file']:frame for frame in receipt['frames']}
        for before, after in pairs:
            assert int(after) - int(before) == 1
            for stem in (before, after):
                retain_frame('full-cast', cast, action, folder, frames[stem+'.jpg'])
for name in ['pixel-final-1.jpg','pixel-final-2.jpg','nexus-final-1.jpg','nexus-final-2.jpg',
             'aureus-final-1.jpg','atlas-1.jpg']:
    copy(STUDY/name, DEST/'comparisons/paper'/name)
capsule = RAW.parent/'20261129-capsule-evaluation'
for cast in CAST:
    copy(capsule/'review-captures'/(cast+'-comparison.jpg'), DEST/'comparisons/capsule'/(cast+'-comparison.jpg'))
for name in ['integrity-verification.json', 'candidate-hashes.json']:
    copy(capsule/name, DEST/'receipts/dispatch-study'/name)
copy(capsule/'review-captures/study.json', DEST/'receipts/dispatch-study/study.json')
copy(capsule/'review-captures/comparisons.jsonl', DEST/'receipts/dispatch-study/comparisons.jsonl')
for attempt in ['atlas-direct', 'atlas-direct-lean5']:
    copy(capsule/attempt/'study.json', DEST/'receipts/dispatch-study'/attempt/'study.json')
    copy(capsule/attempt/'atlas-direct-comparison.jpg', DEST/'comparisons/capsule'/attempt/'atlas-direct-comparison.jpg')
for name in ['candidate.patch', 'atlas-direct.patch', 'atlas-direct-lean5.patch']:
    copy(capsule/name, DEST/'receipts/dispatch-study'/name)
development = RAW.parent/'20261129-polish-bc/development'
for relative in ['c01-independent-recheck/probe.json', 'c01-independent-recheck/active-audio.json',
                 'c01-independent-recheck/b-preservation.json', 'c-browser-c01-v2/receipt.json',
                 'c-browser-c01-v2/run.log', 'c-browser-v1/receipt.json', 'c-browser-v1.log']:
    copy(development/relative, DEST/'receipts/development'/relative)
write(DEST/'selected/index.json', selection)

# Match source maps to their own production, comparison, or harness commit.
def relative_sources(prefix, sources):
    return {prefix+name: digest for name, digest in sources.items()}


maps = [(label, PRODUCTION, audit['sources']['current']) for label, audit in audits.items()]
performance = read(performance_root/'performance/performance.json')
assert performance['completed'] and performance['commit'] == PERFORMANCE_QA and performance['baseline'] == BASE
maps.extend([('performance-base', BASE, performance['sources']['base']),
             ('performance-current', PRODUCTION, performance['sources']['current']),
             ('b-native', PRODUCTION, native_b['sources']['current']),
             ('c-native', PRODUCTION, native_stories['sources']),
             ('paper-native', PRODUCTION, native_paper['sources']),
             ('ceiling-native', PRODUCTION, native_ceiling['sources']),
             ('ui-controls-served', PRODUCTION, ui_receipt['servedSourceHashes']),
             ('ui-controls-helper', PERFORMANCE_QA,
              {name:digest for name, digest in ui_receipt['harness'].items() if name != ui_script}),
             ('c-native-harness', QA, {'visualizer/prototype/qa/polish-c-native.mjs':native_stories['harnessSha256']}),
             ('paper-native-harness', QA, {'visualizer/prototype/qa/polish-c-native.mjs':native_paper['harnessSha256']}),
             ('performance-harness', PERFORMANCE_QA,
              {'visualizer/prototype/qa/polish-c-performance.mjs':performance['harnessSha256']})])
regression = RAW/'regression'
a_desk = read(regression/'a-desk/receipt.json')
a_work = read(regression/'a-work/receipt.json')
ceiling = read(regression/'ceiling/verification.json')
maps.extend([('a-desk-checkout', PRODUCTION, relative_sources('visualizer/prototype/', a_desk['source'])),
             ('a-work-served', PRODUCTION, relative_sources('visualizer/', a_work['sourceHashes'])),
             ('ceiling-controlled', PRODUCTION, ceiling['servedSourceSha256'])])
for suite in ['owner-feedback', 'b-colleague', 'b-vehicles', 'vehicle-disposal', 'c-browser']:
    receipt = read(regression/suite/'receipt.json')
    maps.append((suite, PRODUCTION, receipt['sources']['current']))
    if receipt['sources']['base']:
        maps.append((suite+'-base', receipt['baseline'], receipt['sources']['base']))
    if 'harnessSources' in receipt:
        maps.append((suite+'-harness', QA, relative_sources('visualizer/prototype/qa/', receipt['harnessSources'])))
for group, receipt in runs.items():
    maps.append((group+'-runtime-manifest', PRODUCTION, relative_sources('visualizer/prototype/', receipt['sourceBefore'])))
    maps.append((group+'-harness-manifest', receipt['sourceCommit'], relative_sources('visualizer/prototype/', receipt['harnessBefore'])))
cache = {}
served_checks = []
for label, commit, files in maps:
    for name, expected in files.items():
        key = (commit, name)
        if key not in cache:
            cache[key] = sha(subprocess.check_output(['git','show',commit+':'+name],cwd=REPO))
        assert cache[key] == expected, (label, name, expected, cache[key])
    served_checks.append({'label':label, 'commit':commit, 'files':len(files)})

# All case metadata, including per-frame pose/ownership and source/image hashes,
# remains browsable locally and is retained in a compact complete index in Git.
archive = {}
for p in sorted(RAW.rglob('*.json')):
    archive[str(p.relative_to(RAW))] = read(p)
payload = json.dumps(archive,separators=(',',':')).encode()
with (DEST/'complete-run-index.json.gz').open('wb') as stream:
    with gzip.GzipFile(fileobj=stream,mode='wb',mtime=0) as zipped:
        zipped.write(payload)
write(DEST/'verification.json', {
    'verifiedAt':datetime.now(timezone.utc).isoformat(),
    'baseline':BASE, 'production':PRODUCTION, 'executedQA':QA,
    'performanceQA':PERFORMANCE_QA,
    'rawRoot':str(RAW), 'groups':list(runs), 'fullCastCases':len(audits['full-cast']['cases']),
    'recurringCases':len(audits['recurring']['cases']), 'originalImagesChecked':len(image_checks),
    'servedSourceChecks':served_checks, 'uniqueGitFileChecks':len(cache),
    'uiSupplementScript':{'file':ui_script, 'sha256':ui_receipt['harness'][ui_script]},
    'nativeOriginalHashChecks':native_verified,
    'nativeCopiesWithoutOriginalHash':native_copies_without_origin_hash,
    'archivedReceipts':len(archive), 'selection':len(selection),
    'visualJudgment':'See the three independent reports; this integrity program assigns no visual verdict.'})
print(json.dumps({'imagesChecked':len(image_checks),'servedFilesChecked':len(cache),
                  'archivedReceipts':len(archive),'selectedOriginals':len(selection)}))
