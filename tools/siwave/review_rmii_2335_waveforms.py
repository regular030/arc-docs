"""Guarded native analysis/plots for the fresh2335 d8n run; actual completed exports observed and independently read from enlarged primary53.

run(source_directory, channel_helper_file, frozen_core_file, NEW_analysis_json).
create(oDesktop, source_directory, channel_helper_file, frozen_core_file,
       actual_analysis_json, independent_analysis_sha, NEW_plot_directory).
The analyzer is filesystem-only. Plotting creates display reports/PNGs only;
it never opens/saves a project, edits a netlist, or calls a solver.
"""

import base64
import hashlib
import json
import os
import re
import zlib

NATIVE_BINDINGS_REVIEWED = True
SOURCE_RUN = 'r8f3f298f39176'
MANIFEST_NAME = 'qualified-2335.json'
MANIFEST_SHA = 'a6c4f8c9d5fe6e92d2b41e4c35a0cc1b584eb2ddc69c0db80de37f8940cfa00f'
CHANNEL_SHA = '71071233c5446f1b0ad27903660fcb88e292ac7ce9bcc8bc20e41a3bd1221691'
CORE_SHA = "dd1acbe06b63e123712aabbc4c89dca275a8ff6cab5ef90c7458a75980f1d2fc"
DERIVED_SHA = '423a366fc04979aa7c127d0fb741ef114f2186404d6ff574afe76384f68e663d'
CSV_SHA = {'all_pads': '162d93d7afbb93911ff6e0696f39ea72c97505b17de1770ec2a421da14354f7a', 'logic_controls': '897bcc6549516407313e11dcdb1cf7a9fd16ef432e76f788c4003f89a8487f81'}
CSV_BYTES = {'all_pads': 6595017, 'logic_controls': 1675811}


def require(value, message):
    if not value:
        raise ValueError(message)


def read(path):
    with open(path, "rb") as stream:
        return stream.read()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def execute(data, label, namespace):
    exec(compile(data, label, "exec"), namespace)


def unpack(encoded, expected):
    data = zlib.decompress(base64.b64decode(encoded))
    require(digest(data) == expected, "Reviewed immutable helper changed")
    return data.decode("utf-8").replace("\r\n", "\n")


def current_context(source_directory, channel_helper_file, core_file):
    require(NATIVE_BINDINGS_REVIEWED, "Actual2335 completed-run hashes not observed; disabled template")
    source = os.path.abspath(source_directory)
    require(os.path.basename(source) == SOURCE_RUN
            and os.path.basename(os.path.dirname(source)).lower() == "runs",
            "Only actual2335 r8 derivative allowed")
    require(all(re.match(r"^[0-9a-f]{64}$", value) for value in CSV_SHA.values()),
            "All actual native CSV hashes must be observed before use")
    require(digest(read(channel_helper_file)) == CHANNEL_SHA
            and digest(read(core_file)) == CORE_SHA, "Wrong reviewed channel/core dependency")
    manifest_path = os.path.join(source, MANIFEST_NAME)
    manifest_bytes = read(manifest_path)
    require(digest(manifest_bytes) == MANIFEST_SHA, "Wrong actual2335 qualified manifest")
    q = {"__name__": "arc_2335_completed_channel_guard"}
    execute(read(channel_helper_file), channel_helper_file, q)
    manifest = q["ADAPTER"]["validate_manifest"](json.loads(manifest_bytes.decode("utf-8-sig")))
    require(manifest["source_run"] == SOURCE_RUN, "Manifest source directory differs")
    for role, value in CSV_SHA.items():
        data = read(os.path.join(source, "d8n-output", "d8n-" + role + ".csv"))
        require(digest(data) == value and len(data) == CSV_BYTES[role],
                "Wrong actual2335 native CSV identity: " + role)
    derived = os.path.join(source, "d8n-input", "d8n.sp")
    require(digest(read(derived)) == DERIVED_SHA, "Wrong actual derived800ns circuit")
    return {
        "source": source,
        "channel": os.path.abspath(channel_helper_file),
        "core": os.path.abspath(core_file),
        "manifest": manifest,
        "network_sha": manifest["source_files"][manifest["role_files"]["s18p"]],
        "original_sp_sha": manifest["source_files"][manifest["role_files"]["sp"]],
    }


def transform_context(text, include_metadata):
    for before, after in (("r89bede8489ceb", SOURCE_RUN),
                          ("dec8-channel-qualification.json", MANIFEST_NAME),
                          ("d8f", "d8n"), ("D8F", "D8N")):
        require(before in text, "Reviewed context token missing: " + before)
        text = text.replace(before, after)
    anchor = '    execute(read(adapter_path), adapter_path, adapter)\n'
    if include_metadata:
        require(text.count(anchor) == 1, "Ambiguous reviewed adapter loading")
        text = text.replace(anchor, anchor + '    adapter = adapter["ADAPTER"]\n')
        anchor = '        "case": "d8n",\n'
        require(text.count(anchor) == 1, "Ambiguous waveform result identity")
        text = text.replace(anchor, anchor
            + '        "source_revision": "2026-12-08 23:35 export",\n'
            + '        "current2335_reference_context_represented": True,\n')
    else:
        anchor = '    execute(read(adapter_path), adapter_path, a)\n'
        require(text.count(anchor) == 1, "Ambiguous reviewed plot adapter loading")
        text = text.replace(anchor, anchor + '    a = a["ADAPTER"]\n')
    return text


def definitions(context, plotting=False):
    text = unpack(PLOT_COMPRESSED if plotting else ANALYSIS_COMPRESSED,
                  PLOT_SHA if plotting else ANALYSIS_SHA)
    text = transform_context(text, not plotting)
    n = {"__name__": "arc_actual2335_d8n_reports" if plotting else "arc_actual2335_d8n_math"}
    execute(text, "reviewed2335_d8n_context.py", n)
    n.update(MANIFEST_SHA=MANIFEST_SHA, NETWORK_SHA=context["network_sha"])
    if plotting:
        n.update(ADAPTER=(context["channel"], CHANNEL_SHA),
                 BASE=(context["core"], CORE_SHA), CSV_HASHES=dict(CSV_SHA))
    else:
        n.update(ADAPTER_FILE=context["channel"], ADAPTER_SHA=CHANNEL_SHA,
                 BASE_FILE=context["core"], BASE_SHA=CORE_SHA,
                 ORIGINAL_SP_SHA=context["original_sp_sha"])
    return n


def run(source_directory, channel_helper_file, core_file, new_analysis_json):
    require(not os.path.exists(new_analysis_json), "Refuse existing waveform analysis")
    context = current_context(source_directory, channel_helper_file, core_file)
    return definitions(context)["run"](os.path.dirname(context["core"]),
                                        context["source"], new_analysis_json)


def create(desktop, source_directory, channel_helper_file, core_file,
           analysis_file, expected_analysis_sha, new_plot_directory):
    context = current_context(source_directory, channel_helper_file, core_file)
    require(digest(read(analysis_file)) == expected_analysis_sha, "Actual analysis bytes differ")
    result = json.loads(read(analysis_file).decode("utf-8-sig"))
    require(result["source_revision"] == "2026-12-08 23:35 export"
            and result["current2335_reference_context_represented"] is True
            and result["derived_netlist_sha256"] == DERIVED_SHA,
            "Wrong revision/circuit for completed2335 waveform plots")
    return definitions(context, True)["create"](
        desktop, os.path.dirname(context["core"]), context["source"],
        analysis_file, expected_analysis_sha, new_plot_directory)

ANALYSIS_SHA = '2f53582407c49131ebf93fc70d0366978d195dfd8c6520ea501c2375998bd0b0'
ANALYSIS_COMPRESSED = (
    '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'
    'GQFH0q8h9ld4lR6z+inwfxXpENo='
)

PLOT_SHA = '6ba9a17573dd01aca0ce2ff1a63a02fe8ec5714344b2c49198d6a7d91862602b'
PLOT_COMPRESSED = (
    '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'
    'RK/XmjHJhc5/ANGNK88='
)
