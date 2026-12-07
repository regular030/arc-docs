"""Restore three source-qualified orphan surface net assignments in a COPY.

No copper, route, pad, drill or CAD edit. This pinned simulation derivative is
not a new fabrication export. Native import/connectivity are still unverified.
"""

import copy
import gzip
import hashlib
import io
import json
import os
import tarfile
import tempfile
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

import easyeda_inventory as inventory
import normalize_odb_for_ansys as compat

ROOT = Path(__file__).resolve().parents[2]
SIM = ROOT / 'hardware/motherboard/simulation'
SOURCE = SIM / 'input/odb++_pcb_2026-12-07.tgz'
CAD = ROOT / 'hardware/motherboard/easyeda/ARC Motherboard.eprj2'
ODB_SHA = '1a402e1a66f5b0269676b904c1f71ec97718b42354568c4438971f7b7b9495f0'
CAD_SHA = '0bf6943ff631cddba66e23c757357d3b854f65109655dc0581435bddbfd4a91b'
EDA = 'job/steps/pcb/eda/data'
NET = 'LV_RUN_RAW'
CU = ('top_layer', 'inner_layer1', 'inner_layer2', 'inner_layer3',
      'inner_layer4', 'bottom_layer')
FILL_IDS = ('59599eed988ef8a0', '78660e349cc913f1', 'cd062982e3748e41')
BOUND_MM = Decimal('0.00000127')  # half of source 0.0001 mil quantization
OUT = SIM / 'input/odb++_pcb_2026-12-07.fill-net-qualified.tgz'
MANIFEST = OUT.with_suffix('.manifest.json')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_archive(path):
    members, data = [], {}
    with tarfile.open(path) as archive:
        for member in archive:
            compat.safe_name(member.name)
            require(member.name not in data, 'Duplicate member')
            require(member.isfile() or member.isdir(), 'Unsupported archive entry')
            members.append(member)
            data[member.name] = archive.extractfile(member).read() if member.isfile() else None
    return members, data


def features(data):
    result = []
    for line in data.decode('utf-8').splitlines():
        if line.startswith(('P ', 'L ', 'A ', 'S ', 'T ', 'B ')):
            result.append([line])
        elif result and result[-1][0].startswith('S ') and line.startswith(
                ('OB ', 'OS ', 'OC ', 'OE', 'SE')):
            result[-1].append(line)
    return result


def surface_points(lines):
    require(lines[0].startswith('S P '), 'Expected positive surface')
    require(sum(s.startswith('OB ') for s in lines) == 1, 'Multiple surface rings')
    require(not any(s.startswith('OC ') for s in lines), 'Unexpected surface arc')
    require(lines[-2:] == ['OE', 'SE'], 'Unexpected surface closure')
    points = [tuple(Decimal(v) for v in s.split()[1:3])
              for s in lines if s.startswith(('OB ', 'OS '))]
    require(points[0] == points[-1], 'Surface not explicitly closed')
    return points


def compare_points(cad_points, odb_points):
    require(len(cad_points) == len(odb_points), 'Vertex count differs')
    errors = [abs(a-b) for p, q in zip(cad_points, odb_points) for a, b in zip(p, q)]
    require(max(errors, default=Decimal(0)) <= BOUND_MM, 'Contour exceeds quantization bound')
    return {'vertices_including_closure': len(cad_points),
            'changed_coordinate_count': sum(e != 0 for e in errors),
            'maximum_coordinate_difference_mm': str(max(errors, default=Decimal(0))),
            'per_coordinate_qualification_bound_mm': str(BOUND_MM)}


def qualify(data, cad):
    eda = data[EDA].decode('utf-8')
    layers = next(s for s in eda.splitlines() if s.startswith('LYR ')).split()[1:]
    owners = defaultdict(list)
    net = None
    for line in eda.splitlines():
        if line.startswith('NET '):
            net = line[4:].split(';', 1)[0].strip()
        elif line.startswith('FID C '):
            _, _, layer, fid = line.split()
            owners[(layers[int(layer)], int(fid))].append(net)
    unowned = []
    for layer in CU:
        for fid, _ in enumerate(features(data['job/steps/pcb/layers/'+layer+'/features'])):
            nets = owners[(layer, fid)]
            require(len(nets) <= 1, 'Multiply owned copper feature')
            if not nets:
                unowned.append((layer, fid))
    require(set(unowned) == {('top_layer', i) for i in range(3)},
            'Unexpected orphan copper features')
    streams, active = inventory._sqlite_streams(cad)
    docs = inventory.materialize(streams)
    require(len(active) == 1, 'Expected one active PCB')
    doc = docs[next(iter(active))]
    fills = dict(inventory._active_items(doc, 'FILL'))
    top = features(data['job/steps/pcb/layers/top_layer/features'])
    comparisons = []
    for fid, identity in enumerate(FILL_IDS):
        payload = fills[identity]
        require(payload.get('netName') == NET and payload.get('layerId') == 1
                and payload.get('fillStyle') == 'SOLID', 'Wrong source fill assignment')
        require(len(payload['path']) == 1, 'Unexpected source fill rings')
        raw = payload['path'][0]
        require(raw[2] == 'L', 'Unexpected source fill command')
        values = raw[:2] + raw[3:]
        require(len(values) % 2 == 0 and all(type(v) in (int, float) for v in values),
                'Unsupported source fill path')
        points = [tuple(Decimal(str(v))*Decimal('0.0254') for v in values[i:i+2])
                  for i in range(0, len(values), 2)]
        comparison = compare_points(points, surface_points(top[fid]))
        comparison.update(feature_id=fid, source_fill_id=identity, intended_net=NET)
        comparisons.append(comparison)
    require(eda.count('NET '+NET+'\n') == 1, 'Ambiguous target net record')
    return comparisons, layers.index('top_layer')


def rewrite_eda(eda, layer):
    lines = eda.decode('utf-8').splitlines(keepends=True)
    start = [i for i, s in enumerate(lines) if s.rstrip('\r\n') == 'NET '+NET]
    require(len(start) == 1, 'Target net missing or ambiguous')
    end = next((i for i in range(start[0]+1, len(lines))
                if lines[i].startswith(('NET ', 'PKG '))), len(lines))
    addition = 'SNT PLN S C 0\n' + ''.join('FID C %d %d\n' % (layer, i) for i in range(3))
    return ''.join(lines[:end]).encode() + addition.encode() + ''.join(lines[end:]).encode()


def main():
    require(digest(SOURCE) == ODB_SHA and digest(CAD) == CAD_SHA, 'Source hash changed')
    require(not OUT.exists() and not MANIFEST.exists(), 'Refusing existing outputs')
    members, data = read_archive(SOURCE)
    matches, layer = qualify(data, CAD)
    changed = rewrite_eda(data[EDA], layer)
    descriptor, temporary_name = tempfile.mkstemp(suffix='.tgz', dir=OUT.parent)
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        with temporary.open('wb') as raw, gzip.GzipFile(filename='', mode='wb', fileobj=raw,
                                                       mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode='w', format=tarfile.PAX_FORMAT) as target:
                for member in members:
                    content = changed if member.name == EDA else data[member.name]
                    copied = copy.copy(member)
                    if content is not None:
                        copied.size = len(content)
                    target.addfile(copied, io.BytesIO(content) if content is not None else None)
        _, after = read_archive(temporary)
        require(set(after) == set(data), 'Member set changed')
        changed_members = [k for k in data if data[k] != after[k]]
        require(changed_members == [EDA], 'Unexpected member content change')
        require(digest(SOURCE) == ODB_SHA and digest(CAD) == CAD_SHA, 'Source changed during read')
        manifest = {'status': 'SOURCE_QUALIFIED_EDA_ONLY_DERIVATIVE_NOT_NATIVE_VALIDATED',
                    'warning': 'SIMULATION COPY ONLY. Original CAD/export unchanged. No solver ran.',
                    'source_odb_sha256': ODB_SHA, 'source_cad_sha256': CAD_SHA,
                    'source_cad_not_published': True, 'target_net': NET,
                    'surface_matches': matches, 'changed_members': changed_members,
                    'all_copper_feature_bytes_identical': True,
                    'all_other_member_contents_identical': True,
                    'native_import_validated': False, 'solver_ran': False,
                    'derivative': {'filename': OUT.name, 'sha256': digest(temporary)},
                    'specification': 'https://odbplusplus.com/wp-content/uploads/sites/2/2024/08/odb_spec_user.pdf'}
        # Exclusive publication: never overwrite user files or a previous derivative.
        with OUT.open('xb') as handle:
            handle.write(temporary.read_bytes())
        with MANIFEST.open('x', encoding='utf-8') as handle:
            handle.write(json.dumps(manifest, indent=2)+'\n')
        print(json.dumps(manifest, indent=2))
    finally:
        temporary.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
