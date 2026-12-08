#!/usr/bin/env python3
"""SRC-01: every original image asset -> source archive member, SHA/frame and
screen use; flags unresolved provenance and ROLL / dice / 3D misclassification.

Inputs (all already in the repository):
  original/manifest.json                  installer (data1.cab) file names
  original/Tiles/manifest.json            Dice/TIS.pak members
  original/SourceSPR*/manifest.json       Dice/IMG.pak *.spr frames + SHA256
  docs/evidence/obs-census/census.json    OBS/OBS2/OBS3.pak member inventory
Output: docs/evidence/src01/resource-provenance.json
Usage:  python3 tools/src01-resource-provenance.py [--check]
--check exits 1 when a used asset has no source member, when a recorded SHA
does not match the file, or when a ROLL/dice/3D asset is misclassified.
"""
import hashlib, json, os, re, struct, sys
from collections import Counter, defaultdict
from pathlib import Path

ROG = Path(__file__).resolve().parents[1]
ORIG = ROG / 'original'
OUT = ROG / 'docs' / 'evidence' / 'src01' / 'resource-provenance.json'

# Screen use per folder (what the player sees the asset as).
ROLE = {
    'CardData': 'card portrait (shop, deck, fallback chessman)',
    'CardShop': 'Magic Carden card shop screen',
    'ChatRoom': 'chat room screen (backgrounds, furniture, balloon, roster)',
    'ChatTown': 'chat town region screens',
    'D1Region': 'dice channel region screen',
    'Gif': 'shared buttons and small GUI parts',
    'IMG': 'dice game GUI (top bar, menu, panels)',
    'KnightTown': 'Knight town backdrop parts',
    'MainFrame': 'main frame chrome and toolbar',
    'MainStreet': 'main street buildings',
    'Map': 'map select screen',
    'Region': 'region select screen',
    'Registry': 'chat avatars (Registry bodies)',
    'Room': 'game room lobby screen',
    'WorldMap': 'world map screen',
    'Tiles': 'dice board hex platforms (TIS)',
    'SourceSPR': 'dice game animated GUI (ROLL, event rolls) from IMG.pak .spr',
    'SourceSPRExtra': 'dice game GUI sprites from IMG.pak .spr (2D only)',
    'OBS': 'chessman OBS frames used by the duel and board fallback (top-level)',
    'OBS/action-full': 'chessman board actions (OBS frames)',
    'OBS/action-full-ext': 'chessman board actions, extended tables',
    'OBS/front-reviewed': 'chessman front frames (visually reviewed)',
    'OBS/bulk': 'chessman OBS frames (bulk decode)',
    'OBS/obs23-actors': 'chessman bodies from OBS2/OBS3',
    'OBS/embedded': 'embedded OBS components (effects/parts)',
    'OBS/referenced': 'OBS frames referenced by CHR records',
    'OBS/duel-effects': 'battle (duel) effects',
    'OBS/recovered-wide': 'wide OBS frames (recovered)',
    'OBS/ui': 'dice/battle UI OBS frames',
    'OBS/dice-blocks': 'dice roll frames (2D OBS blocks)',
    'OBS/d6-colorkey-corrected': 'D6 dice faces (2D OBS, colour key fixed)',
}
OBS_DEFAULT_PAK = {  # folders whose file names carry no pak prefix
    'OBS': 'OBS.pak',
    'OBS/action-full': 'OBS.pak', 'OBS/action-full-ext': 'OBS.pak',
    'OBS/front-reviewed': 'OBS.pak', 'OBS/bulk': 'OBS.pak',
    'OBS/d6-colorkey-corrected': 'OBS.pak',
}
PAK_PREFIX = {'obs': 'OBS.pak', 'obs2': 'OBS2.pak', 'obs3': 'OBS3.pak'}
RUNTIME_GLOBS = ['*.js', '*.css', 'index.html', 'original/*.js', 'original/OBS/*.js']


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def png_size(path):
    with path.open('rb') as f:
        head = f.read(24)
    if head[:8] != b'\x89PNG\r\n\x1a\n':
        return None
    return list(struct.unpack('>II', head[16:24]))


def folder(rel):
    parts = rel.split('/')
    return '/'.join(parts[:2]) if parts[0] == 'OBS' and len(parts) > 2 else parts[0]


def load_sources():
    src = {}
    census = json.loads((ROG / 'docs/evidence/obs-census/census.json').read_text())
    packs = {p['name']: p['sha256'] for p in census['packs']}
    members = defaultdict(dict)  # number -> pak -> member record
    for m in census['members']:
        members[int(m['member'].split('.')[0])][m['pak']] = m
    inst = json.loads((ORIG / 'manifest.json').read_text())
    for r in inst['resources']:
        # The installer archive itself is not in the repository: the member
        # is identified by its original file name, without a member SHA.
        src[r['image']] = dict(archive='installer data1.cab (4Leaf_Files)',
                               archiveSHA1=census['installerSHA1'], member=r['original'],
                               frame=0, level='VERIFIED-NAME')
    tiles = json.loads((ORIG / 'Tiles/manifest.json').read_text())
    for tid, t in tiles['tiles'].items():
        src['Tiles/%s.png' % tid] = dict(archive='Dice/TIS.pak', member='%s (TIS index)' % tid,
                                         frame=0, frames=t.get('frames', 1), level='VERIFIED')
    for name in ('SourceSPR', 'SourceSPRExtra'):
        man = json.loads((ORIG / name / 'manifest.json').read_text())
        arch = man.get('archiveSHA256') or man.get('sourceSHA256')
        sprites = man.get('spriteAnimations') or man.get('sprites') or {}
        for member, spr in sprites.items():
            for fr in spr.get('frames', []):
                rel = fr['url'].replace('./original/', '')
                src[rel] = dict(archive='Dice/IMG.pak', archiveSHA256=arch,
                                member=spr.get('member', member),
                                memberSHA256=spr.get('sourceSHA256'), frame=fr['index'],
                                frameSHA256=fr.get('sha256'), level='VERIFIED',
                                classifiedNative2DOnly=man.get('classifiedNative2DOnly', True))
    return src, members, packs


OBS_NAME = re.compile(r'^(?:(obs[23]?)-)?(\d{4})-(?:([cb])(\d+)-)?(\d+)\.png$')


def obs_source(rel, members, packs):
    m = OBS_NAME.match(rel.split('/')[-1])
    if not m:
        return None, 'unparsed OBS file name'
    prefix, num, kind, block, frame = m.groups()
    num, frame = int(num), int(frame)
    pak = PAK_PREFIX.get(prefix) if prefix else OBS_DEFAULT_PAK.get(folder(rel))
    cands = members.get(num, {})
    if not pak:
        shas = {r['sourceSHA256'] for r in cands.values()}
        if len(cands) == 1:
            pak = next(iter(cands))
        elif len(cands) > 1 and len(shas) == 1:
            # byte-identical member in several paks (e.g. 1223.obs in OBS.pak
            # and OBS2.pak): either pak is the source, record both.
            pak = ' = '.join(sorted(cands))
            rec = next(iter(cands.values()))
            return dict(archive=pak, member=rec['member'], memberSHA256=rec['sourceSHA256'],
                        frame=frame, memberFrames=rec.get('frames'), level='VERIFIED',
                        note='identical member bytes in ' + ', '.join(sorted(cands))), None
        else:
            return None, 'member %04d exists in %s; folder gives no pak' % (num, sorted(cands) or 'none')
    rec = cands.get(pak)
    if not rec:
        # The Dice OBS.pak members (1167-1175, 1223 ...) are listed under their
        # census pak name; an unprefixed number found in exactly one pak wins.
        if len(cands) == 1:
            pak, rec = next(iter(cands.items()))
        else:
            return None, 'member %04d not in %s inventory' % (num, pak)
    out = dict(archive=pak, archiveSHA256=packs.get(pak), member=rec['member'],
               memberSHA256=rec['sourceSHA256'], frame=frame, memberFrames=rec.get('frames'),
               level='VERIFIED')
    if kind:
        out['component'] = ('block' if kind == 'b' else 'component') + ' ' + block
    elif rec.get('frames') and frame >= rec['frames'] and not kind:
        out['level'] = 'INFERRED'
        out['note'] = 'frame index %d beyond the %d decoded frames of the member header' % (frame, rec['frames'])
    return out, None


def runtime_text():
    text = []
    for g in RUNTIME_GLOBS:
        for p in sorted(ROG.glob(g)):
            if p.is_file():
                text.append(p.read_text(encoding='utf8', errors='replace'))
    return '\n'.join(text)


def usage(rel, code, templ):
    base = rel.rsplit('/', 1)[-1]
    if ('original/' + rel) in code or ('/' + rel) in code:
        return 'direct'
    if base in code and len(base) > 8:
        return 'direct-name'
    if folder(rel) in templ:
        return 'template'
    return 'unreferenced'


def classify_issues(rel, prov):
    issues = []
    low = rel.lower()
    name = rel.split('/')[-1].lower()
    if re.search(r'(?<!sc)roll', name):
        if not prov or prov.get('archive') != 'Dice/IMG.pak' or 'roll' not in str(prov.get('member', '')).lower():
            issues.append('ROLL art not traced to an IMG.pak *roll*.spr member')
    if folder(rel) in ('OBS/dice-blocks', 'OBS/d6-colorkey-corrected'):
        if not prov or not str(prov.get('archive', '')).startswith('OBS'):
            issues.append('dice frame not traced to an OBS member')
    if re.search(r'(^|/)(3d|mesh|model|mve)(/|[-_.])', low):
        issues.append('asset claims 3D/mesh/model, but no MVE mesh is recovered')
    if prov and prov.get('classifiedNative2DOnly') is False:
        issues.append('IMG.pak sprite not classified 2D-only')
    return issues


def main():
    check = '--check' in sys.argv
    src, members, packs = load_sources()
    code = runtime_text()
    templ = {f for f in ROLE if ('original/' + f + '/') in code or ("'" + f + "/") in code
             or ('"' + f + '/') in code or ('/' + f.split('/')[-1] + '/') in code}
    rows, unresolved, bad_sha, issues = [], [], [], []
    counts = Counter()
    for p in sorted(ORIG.rglob('*.png')):
        rel = p.relative_to(ORIG).as_posix()
        f = folder(rel)
        digest = sha(p)
        prov, why = (src.get(rel), None)
        if prov is None and (f == 'OBS' or f.startswith('OBS/')):
            prov, why = obs_source(rel, members, packs)
        use = usage(rel, code, templ)
        if prov and prov.get('frameSHA256') and prov['frameSHA256'] != digest:
            bad_sha.append(rel)
        iss = classify_issues(rel, prov)
        if iss:
            issues.append([rel, iss])
        if prov is None:
            unresolved.append([rel, why or 'no manifest entry', use])
        counts[(f, use, 'resolved' if prov else 'unresolved')] += 1
        rows.append([rel, digest, png_size(p), f, ROLE.get(f, 'UNCLASSIFIED'), use,
                     prov.get('archive') if prov else None, prov.get('member') if prov else None,
                     prov.get('frame') if prov else None, prov.get('level') if prov else 'UNRESOLVED'])
    used_unresolved = [u for u in unresolved if u[2] != 'unreferenced']
    unclassified = sorted({r[3] for r in rows if r[4] == 'UNCLASSIFIED'})
    by_folder = defaultdict(lambda: Counter())
    for (f, use, res), n in counts.items():
        by_folder[f][use] += n
        by_folder[f][res] += n
    report = dict(
        task='SRC-01', generated='tools/src01-resource-provenance.py',
        sources=dict(installer='original/manifest.json', tis='original/Tiles/manifest.json',
                     img='original/SourceSPR*/manifest.json', obs='docs/evidence/obs-census/census.json'),
        archives=dict(packs, **{'installer data1.cab SHA1': json.loads((ROG / 'docs/evidence/obs-census/census.json').read_text())['installerSHA1']}),
        totals=dict(assets=len(rows), resolved=len(rows) - len(unresolved), unresolved=len(unresolved),
                    usedUnresolved=len(used_unresolved), frameShaMismatch=len(bad_sha),
                    misclassified=len(issues), unclassifiedFolders=unclassified,
                    unreferenced=sum(1 for r in rows if r[5] == 'unreferenced'),
                    byLevel=dict(Counter(r[9] for r in rows)),
                    rollAssets=[r[0] for r in rows if re.search(r'(?<!sc)roll', r[0].split('/')[-1].lower())]),
        folders={f: dict(role=ROLE.get(f, 'UNCLASSIFIED'), **c) for f, c in sorted(by_folder.items())},
        misclassified=issues, frameShaMismatch=bad_sha, unresolved=unresolved,
        columns=['path', 'sha256', 'size', 'folder', 'screenUse', 'runtimeUse', 'archive', 'member', 'frame', 'level'],
        assets=rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(json.dumps(report['totals'], ensure_ascii=False))
    if check and (used_unresolved or bad_sha or issues or unclassified):
        print('SRC-01 CHECK FAILED', json.dumps(dict(usedUnresolved=used_unresolved[:20], badSha=bad_sha[:20],
                                                    misclassified=issues[:20], unclassified=unclassified), ensure_ascii=False))
        sys.exit(1)


if __name__ == '__main__':
    main()
