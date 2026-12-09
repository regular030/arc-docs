"""Read-only native Z0 exports from the frozen 22:13 board, not whole-link acceptance.

review(config) takes the actual current project/preparation hashes, exact native
paths and a NEW output JSON in the scan folder. No Ansys calls or source writes.
The two immutable pure parsers are inherited byte-for-byte from reviewed99ec.
"""
import base64
import hashlib
import json
import os
import zlib

NATIVE_BINDINGS_REVIEWED = True
RAW_SHA256 = "bb565a1ef12116f1621335b2ec3eb72968599c6fcf2d1b23c0dd990f42008d7b"
CAD_SHA256 = "7f1180ef4af6cd2405e5c5e4941874780e9996a7d7195bb179036cd0786ec04d"
COMPAT_SHA256 = "039436817684cc2d0ef79fbf82e6241806c03c93c04444ca1070480257b930e8"
SOURCE_SHA256 = "355299ac7258b64b49d49c5492e12bc272eac7adf571f680ce55f69010c626d2"
IMPORT_READINESS_SHA256 = "34117380989de75131e23c6bd4b81b12c2cf891eafa5ccc6b9f8a2505e706d9b"
PROJECT_TAIL = "/runs/z81fb552f9643e/p.siw"
SOURCE_TAIL = "/runs/n8fa0c46303911/p.siw"
SIMULATION = "d8m2213z"
MDI_NAMES = tuple(p + "_" + s for p in ("ETH_TX", "ETH_RX", "KETH_TX", "KETH_RX") for s in ("P", "N"))
REVIEWED_SHA256 = "99ec896bf348d06e6b462218099abd4e05829d526d4576e1cbf2fbb1406b358f"

def require(value, message):
    if not value:
        raise ValueError(message)

def load_source():
    require(NATIVE_BINDINGS_REVIEWED, "UNBOUND TEMPLATE: actual native source/readiness hashes still required")
    data = zlib.decompress(base64.b64decode(REVIEWED_COMPRESSED))
    require(hashlib.sha256(data).hexdigest() == REVIEWED_SHA256, "Reviewed result reader changed")
    text = data.decode("utf-8").replace("\r\n", "\n")
    changes = (
        ("/runs/z8c2709cdc9aa5/p.siw", PROJECT_TAIL, 1),
        ("/runs/n88e66b1762e87/p.siw", SOURCE_TAIL, 1),
        ("2d81b31ca507537e71096bdd306a5f42567e21c7bd113d480eef152574a9abcd", SOURCE_SHA256, 1),
        ("851a95eac50d6ab306f46425decf77a25b8af09b8cec050b2f2b4ba4423fcc36", RAW_SHA256, 1),
        ("6920e9b7be7e41270a6d9533a9099d8d34348af8b5977a625f8311496567860d", COMPAT_SHA256, 1),
        ("d8g0620z", SIMULATION, 4),
        ("FRESH0620_NATIVE_Z0_FLAGGED_EXPORTS_READ_AND_MATCHED_NO_ACCEPTANCE", "FRESH2213_NATIVE_Z0_FLAGGED_EXPORTS_READ_AND_MATCHED_NO_ACCEPTANCE", 1),
        ("Only actual fresh z8c270/n88e native paths allowed", "Only actual fresh2213 z81fb552f9643e/n8fa0c native paths allowed", 1),
        ("source_mapped_internal_TX_positive_leg_current_matches", "historical_0620_TX_anchor_matches_in_new_flagged_records", 2),
        ("FRESH_INTERNAL_TX ", "HISTORICAL_0620_ANCHOR_NOT_CURRENT_ROUTE ", 1),
    )
    for before, after, count in changes:
        require(text.count(before) == count, "Ambiguous2213 result-context transform: " + before)
        text = text.replace(before, after)
    anchor = '    prep = json.loads(prep_data.decode("utf-8-sig"))\n'
    require(text.count(anchor) == 1, "Ambiguous preparation guard insertion")
    extra = ("    require(prep['fresh_import_readiness_sha256'] == IMPORT_READINESS_SHA256 "
             "and set(prep['source_snapshot']['disjoint_flags']) == set(MDI_NAMES) "
             "and all(v is False for v in prep['source_snapshot']['disjoint_flags'].values()), "
             "'Wrong2213 import custody or nonzero source topology flags')\n")
    text = text.replace(anchor, anchor + extra)
    anchor = '        source_native_sha256=SOURCE_SHA,\n'
    require(text.count(anchor) == 1, "Ambiguous result identity insertion")
    text = text.replace(anchor, anchor + '        source_cad_sha256=CAD_SHA256,\n        import_readiness_sha256=IMPORT_READINESS_SHA256,\n')
    n = {"__name__":"arc_fresh2213_result_reader", "CAD_SHA256":CAD_SHA256,
         "IMPORT_READINESS_SHA256":IMPORT_READINESS_SHA256, "MDI_NAMES":MDI_NAMES}
    exec(compile(text, "reviewed99ec_current2213.py", "exec"), n)
    return n

def review(config):
    # Validate the original import record before invoking even the pure parsers.
    source = config["source_file"]
    require(REVIEWED['canonical'](source).endswith(SOURCE_TAIL), "Wrong2213 pristine source path")
    record_path = os.path.join(os.path.dirname(os.path.abspath(source)), "dec8-import-readiness.json")
    record_bytes = REVIEWED['read'](record_path)
    require(hashlib.sha256(record_bytes).hexdigest() == IMPORT_READINESS_SHA256,
            "Actual2213 import-readiness hash differs; do not substitute0620 evidence")
    record = json.loads(record_bytes.decode('utf-8-sig'))
    require(record['status'] == 'PRISTINE_2213_IMPORT_VERIFIED_NO_SOLVE'
            and record['source_sha256'] == SOURCE_SHA256
            and record['input_odb_sha256'] == RAW_SHA256
            and record['cad_sha256'] == CAD_SHA256
            and record['actual_import_archive_sha256'] == COMPAT_SHA256
            and REVIEWED['canonical'](record['project']) == REVIEWED['canonical'](source),
            "Wrong2213 native source or import provenance")
    result = REVIEWED['review'](config)
    require(REVIEWED['read'](record_path) == record_bytes, "2213 import record changed during review")
    return result

REVIEWED_COMPRESSED = (
    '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'
    'fnxd+P8D7XXcQA=='
)

REVIEWED = load_source()


def compact_report(result, start=0, count=None):
    """Return lossless selected flagged rows and summaries; no parser/model change."""
    require(result['simulation'] == SIMULATION
            and result['input_raw_odb_sha256'] == RAW_SHA256
            and result['source_cad_sha256'] == CAD_SHA256
            and result['source_native_sha256'] == SOURCE_SHA256
            and result['import_readiness_sha256'] == IMPORT_READINESS_SHA256,
            'Compact output requires the actual2213 reviewed result')
    records = result['csv']['records']
    require(start >= 0 and int(start) == start, 'Nonnegative whole start row required')
    require(count is None or (count >= 0 and int(count) == count),
            'Nonnegative whole row count required')
    start = int(start)
    count = None if count is None else int(count)
    require(start <= len(records), 'Start row is beyond the actual flagged records')
    end = len(records) if count is None else min(len(records), start + count)
    columns = ['csv_row', 'net', 'layer', 'type', 'impedance_ohm',
               'segment_length_mm', 'start_x_mm', 'start_y_mm',
               'end_x_mm', 'end_y_mm', 'deviation_percent']
    rows = [[r['csv_row'], r['net'], r['layer'], r['type'], r['impedance_ohm'],
             r['segment_length_mm'], r['start_mm'][0], r['start_mm'][1],
             r['end_mm'][0], r['end_mm'][1], r['deviation_percent']]
            for r in records[start:end]]
    return {
        'simulation': SIMULATION,
        'source_raw_odb_sha256': RAW_SHA256,
        'native_project': PROJECT_TAIL,
        'columns': columns,
        'rows': rows,
        'total_flagged_rows': len(records),
        'slice_start': start,
        'slice_end_exclusive': end,
        'all_flagged_rows_included': start == 0 and end == len(records),
        'per_leg_layer_columns': ['net', 'layer', 'flagged_rows',
                                  'minimum_flagged_ohm', 'maximum_flagged_ohm'],
        'per_leg_layer': [[r['net'], r['layer'], r['flagged_leg_records'],
                           r['minimum_flagged_record']['impedance_ohm'],
                           r['maximum_flagged_record']['impedance_ohm']]
                          for r in result['csv']['per_leg_layer']],
        'all_mdi_leg_columns': ['net', 'flagged_rows',
                               'minimum_flagged_ohm', 'maximum_flagged_ohm'],
        'all_mdi_legs': [[net, len([r for r in records if r['net'] == net]),
                          min([r['impedance_ohm'] for r in records if r['net'] == net])
                          if any(r['net'] == net for r in records) else None,
                          max([r['impedance_ohm'] for r in records if r['net'] == net])
                          if any(r['net'] == net for r in records) else None]
                         for net in sorted(MDI_NAMES)],
        'native_html_summary_tables_as_exported': result['native_html_tables'],
        'source_assets': result['source_assets'],
        'scope': 'Flagged DP/DN-matched records only; not a complete normal profile.',
        'solver_called': False,
        'board_pass': False,
        'whole_link_or_timing_pass': False,
    }


def print_compact(result, start=0, count=None):
    packet = compact_report(result, start, count)
    print('FRESH2213_COMPACT_JSON ' + json.dumps(packet, separators=(',', ':')))
    return packet
