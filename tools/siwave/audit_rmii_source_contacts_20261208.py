"""Read-only positive-copper contact proof for the 18 pinned Dec8 RMII nets.

Uses the reviewed per-layer Decimal contact engine without modifying it. Its
MDI-only 0.127 mm whole-end-disk test is replaced by an explicit positive-area
intersection witness for differing digital trace widths. No source/native
geometry, materials, connectivity flags or solver state is changed.
"""
from pathlib import Path
from collections import Counter
import ast
import hashlib
import inspect
import json
import textwrap

import audit_ethernet_contacts as engine

ROOT = Path(__file__).resolve().parents[2]
SIM = ROOT / "hardware/motherboard/simulation"
RAW = SIM / "input/odb++_pcb_2026-12-08.tgz"
RAW_SHA = "7acf31608e751cdf3d922a3beb9214bbb7ae3ddc49efc22ffd8304dbe6d0b95d"
IMPORTER = ROOT / "tools/siwave/siwave_import_dec8.py"
OUT = SIM / "independent-rmii-source-contact-audit-2026-12-08.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    assert digest(RAW) == RAW_SHA, "Source changed"
    before = {str(p): digest(p) for p in (RAW, IMPORTER, Path(engine.__file__))}
    statements = ast.parse(IMPORTER.read_text(encoding="utf-8")).body
    expected = next(
        ast.literal_eval(n.value)
        for n in statements
        if isinstance(n, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "EXPECTED_PINS" for t in n.targets)
    )
    assert len(expected) == 18
    source = inspect.getsource(engine.main)
    body = textwrap.dedent(source[source.index("\n") + 1 :])
    body = body[:body.index("compat = tarfile.open")]
    old = ('inside_margin(p, pt) >= D(".127")', 'inside_margin(r, pt) >= D(".127")')
    assert all(body.count(token) == 1 for token in old), "Reviewed engine shape changed"
    for token in old:
        body = body.replace(token, token.replace('>= D(".127")', '> D(0)'))
    pin_key = '"pin": c["name"] + "." + pin_name,'
    assert body.count(pin_key) == 1
    body = body.replace(pin_key, pin_key + ' "graph_group": find(idx[id(r)]),')
    witness_key = '"component_to_pad_coordinate_error_mm": "0",'
    assert body.count(witness_key) == 1
    body = body.replace(
        witness_key,
        witness_key + '''
                        "interior_overlap_witnesses": [
                            {"trace_feature": line["fid"],
                             "trace_radius_mm": str(dsize(line["symbol"])[0] / 2),
                             "endpoint_pad_interior_margin_mm": str(m),
                             "positive_common_disk_radius_mm": str(min(m, dsize(line["symbol"])[0] / 2))}
                            for line, pt, m in disk_contacts
                        ],''',
    )
    net_key = '"net": net,'
    assert body.count(net_key) == 1
    body = body.replace(
        net_key,
        net_key + ' "group_features": {str(k): [{"layer":x["layer"],"fid":x["fid"],"shape":x["shape"],"raw":x["raw"]} for i,x in enumerate(cu) if find(i)==k] for k in counts},',
    )
    namespace = engine.__dict__.copy()
    namespace.update(SRC=RAW, TARGETS=tuple(sorted(expected)))
    exec(compile(body, "reviewed_contact_engine_selected_nets", "exec"), namespace)
    rows = namespace["result"]
    nets = []
    for r in rows:
        pads = r["component_pad_contacts"]
        wanted = sorted(ref + "." + pin for ref, pin in expected[r["net"]])
        assert sorted(p["pin"] for p in pads) == wanted
        names = Counter(p["pin"] for p in pads)
        groups = {p["graph_group"] for p in pads}
        terminal_group = str(next(iter(groups))) if len(groups) == 1 else None
        orphan = {k: v for k, v in r["group_features"].items() if k != terminal_group}
        assert all(p["positive_copper_overlap"] for p in pads)
        for p in pads:
            assert p["incident_segment_spans_complete_radial_annulus"] or all(
                float(w["positive_common_disk_radius_mm"]) > 0
                for w in p["interior_overlap_witnesses"]
            )
        nets.append({
            "net": r["net"],
            "expected_component_pads": wanted,
            "all_terminal_pads_share_source_component": len(groups) == 1,
            "positive_contact_graph_component_count": r["positive_contact_graph_component_count"],
            "orphan_groups_outside_terminal_component": orphan,
            "trace_segments_by_layer": r["trace_segments_by_layer"],
            "route_layer_class": "single_layer" if len(r["trace_segments_by_layer"]) == 1 else "multiple_layers",
            "duplicate_trace_feature_count": r["duplicate_trace_feature_count"],
            "duplicate_component_pad_labels": {k:v for k,v in names.items() if v > 1},
            "component_pad_contacts": pads,
            "plated_stacks": r["plated_stacks"],
        })
    assert all(n["all_terminal_pads_share_source_component"] for n in nets)
    assert all(n["positive_contact_graph_component_count"] == 1 for n in nets if n["net"] != "ETH_REF_CLK")
    assert before == {str(p):digest(p) for p in (RAW, IMPORTER, Path(engine.__file__))}
    result = {
        "recorded_on":"2026-12-08",
        "status":"ALL_18_SOURCE_TERMINAL_SETS_CONNECTED_NATIVE_FLAGS_UNRECONCILED",
        "source_raw_sha256":RAW_SHA,
        "native_geometry_modified":False,"cad_modified":False,"solver_ran":False,"board_pass":False,
        "method":"Exact Decimal per-layer endpoint unions plus positive-area trace-end/pad overlap. Each SMD overlap has a strictly positive common disk radius bounded by both pad interior margin and actual trace radius. Via unions require a co-located plated six-layer SNT stack; no arbitrary all-layer XY joins, snapping or extrapolation.",
        "scope":"Source copper connectivity proof, not native import connectivity, timing, impedance, unrelated-net-short or full-board DRC proof. Native disjoint observations remain unresolved and must not be silently cleared or waived.",
        "engine_sha256":before[str(Path(engine.__file__))],
        "importer_pin_contract_sha256":before[str(IMPORTER)],
        "reproduction_script":"tools/siwave/audit_rmii_source_contacts_20261208.py",
        "reproduction_script_sha256":digest(Path(__file__)),
        "source_hashes_preserved":True,"nets":nets,
    }
    with OUT.open("x",encoding="utf-8") as handle:
        json.dump(result,handle,indent=2);handle.write("\n")
    print(json.dumps([{
        "net":r["net"],"terminal_sets_connected":r["all_terminal_pads_share_source_component"],
        "source_components":r["positive_contact_graph_component_count"],
        "layers":r["trace_segments_by_layer"],"orphan_group_count":len(r["orphan_groups_outside_terminal_component"])
    } for r in nets],indent=2))


if __name__ == "__main__":
    main()
