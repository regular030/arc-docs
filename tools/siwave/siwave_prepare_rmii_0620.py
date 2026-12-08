"""One NEW simulation copy: fresh199 models, nine correct R values, six artifacts OFF.

native_main(oApp, config): source_file, output_dir, import_helper_file,
import_record_sha256, original_ce_file. Hash-pinned actual06:20 source/export.
No solver, CAD, copper, conductor, thickness, firmware or vendor model edit.
The nine physical resistors occur once inside the eventual extracted channel.
Fresh CE export/readback and SIwizard review remain mandatory before extraction.
"""

import base64
import hashlib
import json
import os
import zlib
from decimal import Decimal

SOURCE_SHA256 = "2d81b31ca507537e71096bdd306a5f42567e21c7bd113d480eef152574a9abcd"
SOURCE_TAIL = "/runs/n88e66b1762e87/p.siw"
CE_SHA256 = "19ae155d337ce3d9c63368da75f65f3caf9067d0012d7c01e9e5b7426130e5ee"
IMPORTER_SHA256 = "3575554d45a2756e31f873424ba7e8288998d9e82d8bbcb665365397554894c6"
RAW_SHA256 = "851a95eac50d6ab306f46425decf77a25b8af09b8cec050b2f2b4ba4423fcc36"
CAD_SHA256 = "f84e8a52c14a9add6e0285a0df9fe0bc752b6df9d4b67700e283fe409293096b"
COMPAT_SHA256 = "6920e9b7be7e41270a6d9533a9099d8d34348af8b5977a625f8311496567860d"

ARTIFACTS = (
    ("CN1", "B8B-XH-A(LF)(SN)", "cap", "1E-09", "CN1", "GND", "1", "LOGIC_3V3", "2"),
    ("CN2", "B8B-XH-A(LF)(SN)", "cap", "1E-09", "CN2", "GND", "1", "LOGIC_3V3", "2"),
    ("CN3", "ZX-XH2.54-4PZZ", "cap", "1E-09", "CN3", "GND", "1", "DUMMY", "2"),
    ("RJ1", "RC00234", "res", "50", "RJ1", "KETH_TX_P", "1", "ETH_SHIELD", "11"),
    ("CN4_0", "SM02B-SRSS-TB(LF)(SN)", "cap", "1E-09", "CN4", "DUMMY", "4", "GND", "1"),
    ("CN4_1", "SM02B-SRSS-TB(LF)(SN)", "cap", "1E-09", "CN4", "LOGIC_5V", "2", "DUMMY", "3"),
)


def require(value, message):
    if not value:
        raise RuntimeError(message)


def execute(data, label, namespace):
    exec(compile(data, label, "exec"), namespace)


def unpack(encoded, expected):
    data = zlib.decompress(base64.b64decode(encoded))
    require(hashlib.sha256(data).hexdigest() == expected, "Reviewed helper bytes changed")
    return data


def read(path):
    with open(path, "rb") as stream:
        return stream.read()


def sha(path):
    return hashlib.sha256(read(path)).hexdigest()


def load_sources():
    original = unpack(BASE_COMPRESSED, BASE_SHA256).decode("utf-8").replace("\r\n", "\n")
    edits = (
        (
            'IMPORT_HELPER_SHA256 = "'
            'bda6e749d67078f9015b5a6193025bc1651ffa62e4eeb73d6d1a0fcb799f832d"',
            'IMPORT_HELPER_SHA256 = "' + IMPORTER_SHA256 + '"',
        ),
        ('not any(v for n, v in flags.items() if n != "ETH_REF_CLK")', "not any(flags.values())"),
        (
            "        require(\n"
            '            active(doc, "RLC") == sorted(expected) and len(expected) == 197,',
            "        finalize_models(doc, expected, record, text)\n        require(\n"
            '            active(doc, "RLC") == sorted(expected) and len(expected) == 193,',
        ),
        ('prefix = "ARC_DEC8_RMII_"', 'prefix = "ARC_0620_RMII_"'),
    )
    for before, after in edits:
        require(original.count(before) == 1, "Ambiguous reviewed preparation transform")
        original = original.replace(before, after)
    b = {"__name__": "arc_reviewed_rmii_304371_current0620"}
    execute(original, "reviewed_rmii_304371_0620.py", b)
    r = {"__name__": "arc_reviewed_fresh_ce_reader"}
    execute(unpack(READER_COMPRESSED, READER_SHA256), "reviewed_rmii_0620_ce.py", r)
    return b, r


def qualify_rows(rows, snapshot, b):
    READER["require_original_inventory"](rows, snapshot["active_circuit_elements"]["RLC"])
    for ref, part, resistance, pnet, nnet in b["FIXES"]:
        row = rows[ref]
        require(
            row["kind"] == "res"
            and row["part"] == part
            and Decimal(row["numeric_tokens"][0]) == Decimal(str(resistance)) * Decimal("0.000001")
            and row["numeric_tokens"][1:] == ["0", "0"]
            and (row["positive_net"], row["negative_net"]) == (pnet, nnet)
            and (row["positive_terminal"], row["negative_terminal"])
            == ("2(" + ref + ")", "1(" + ref + ")"),
            "Fresh original resistor value/part/pads differ: " + ref,
        )
    for ref, part, kind, value, physical, pnet, ppin, nnet, npin in ARTIFACTS:
        row = rows[ref]
        require(
            row["kind"] == kind
            and row["part"] == part
            and row["numeric_tokens"] == [value, "0", "0"],
            "Source-qualified connector placeholder differs: " + ref,
        )
    require(rows["C3"]["active"], "Real isolation capacitor C3 is not active")


def connector_pads(doc, helper):
    facts, cache = [], {}
    for ref, part, kind, value, physical, pnet, ppin, nnet, npin in ARTIFACTS:
        ends = []
        for net, pin in ((pnet, ppin), (nnet, npin)):
            key = (net, physical)
            if key not in cache:
                pins, parts, refs = [], [], []
                require(
                    helper["boolean"](
                        doc.ScrGetPinsOnNet(net, "ANY", physical, pins, parts, refs)
                    ),
                    "Cannot read physical connector pad ownership",
                )
                require(len(pins) == len(parts) == len(refs), "Misaligned connector pin arrays")
                cache[key] = [(str(p), str(v), str(r)) for p, v, r in zip(pins, parts, refs)]
            hits = [v for v in cache[key] if v == (pin, part, physical)]
            require(len(hits) == 1, "Wrong physical connector pad: " + ref + "/" + pin)
            ends.append({"net": net, "pin": pin, "part": part, "component": physical})
        facts.append(
            {
                "reference": ref,
                "part": part,
                "kind": kind,
                "value_in_section_units": value,
                "physical_reference": physical,
                "positive": ends[0],
                "negative": ends[1],
            }
        )
    return facts


def prepare(app, config, text):
    b, unused_reader = load_sources()
    cfg = dict(config)
    source = b["canonical"](cfg["source_file"])
    require(source.replace(chr(92), "/").lower().endswith(SOURCE_TAIL), "Wrong fresh source path")
    require(sha(source) == SOURCE_SHA256, "Fresh pristine native hash differs")
    cfg["source_sha256"] = SOURCE_SHA256
    original_ce = cfg["original_ce_file"]
    require(sha(original_ce) == CE_SHA256, "Actual fresh original CE bytes differ")
    rows = READER["parse_ce"](read(original_ce))
    record_path = os.path.join(os.path.dirname(source), "dec8-import-readiness.json")
    record_sha = str(cfg["import_record_sha256"])
    require(
        len(record_sha) == 64 and sha(record_path) == record_sha,
        "Independent fresh import-record hash differs",
    )
    imported = json.loads(read(record_path).decode("utf-8-sig"))
    require(
        imported["status"] == "PRISTINE_0620_IMPORT_VERIFIED_NO_SOLVE"
        and imported["source_sha256"] == SOURCE_SHA256
        and b["canonical"](imported["project"]) == source
        and imported["input_odb_sha256"] == RAW_SHA256
        and imported["cad_sha256"] == CAD_SHA256
        and imported["actual_import_archive_sha256"] == COMPAT_SHA256,
        "Wrong current source import provenance",
    )
    imported_module = b["load_helper"](cfg["import_helper_file"])
    # The fresh wrapper exports native primitives in its hash-pinned BASE namespace.
    # Its BASE already points inspect() at the full199 guarded fresh implementation.
    helper = dict(imported_module["BASE"])
    inspect_original = helper["inspect"]
    preflight = {}

    def inspect(doc):
        result = inspect_original(doc)
        if not preflight:
            require(
                result["active_circuit_elements"]["RLC"]
                == imported["source_snapshot"]["active_circuit_elements"]["RLC"],
                "Fresh native and saved original inventories differ",
            )
            qualify_rows(rows, result, b)
            require(
                not any(result["rmii_disjoint_flags"].values()),
                "Fresh RMII terminal flags require proper reopen/investigation",
            )
            preflight["connector_pad_facts"] = connector_pads(doc, helper)
        return result

    helper = dict(helper)
    helper["inspect"] = inspect
    b["load_helper"] = lambda path: helper

    def finalize(doc, expected, result, make_text):
        require(len(expected) == 199, "Nine replacements changed source model count")
        for item in preflight["connector_pad_facts"]:
            ref, kind = item["reference"], item["kind"]
            identity = item["part"] + " " + ref
            require(identity in expected, "Placeholder identity missing: " + ref)
            p, n = make_text(), make_text()
            b["zero"](doc.ScrGetCktElemTerminalNetNames(ref, kind, p, n))
            actual = (str(p), str(n))
            old = rows[ref]
            allowed = [
                (old["positive_net"], old["negative_net"]),
                (item["positive"]["net"], item["negative"]["net"]),
            ]
            require(actual in allowed, "Unexpected connector auto-binding: " + ref)
            item["native_terminal_nets_before_disable"] = list(actual)
            item["original_ce_row"] = rows[ref]
            b["zero"](doc.ScrActivateCktElem(ref, kind, False))
            expected.remove(identity)
        require(len(expected) == 193, "Six-only connector deactivation count differs")
        result.update(
            source_revision="2026-12-08 06:20 export",
            source_cad_sha256=CAD_SHA256,
            source_original_ce_sha256=CE_SHA256,
            source_import_record_sha256=record_sha,
            source_original_defined_rlc_count=199,
            expected_final_defined_rlc_count=208,
            expected_final_active_rlc_count=193,
            expected_final_inactive_rlc_count=15,
            disabled_connector_artifacts=preflight["connector_pad_facts"],
            other_original_rows_expected_unchanged=184,
            fresh_ce_numeric_and_binding_proof_required=True,
            native_connector_aliases_are_physical_CAD_renames=False,
        )

    b["finalize_models"] = finalize
    result = b["prepare"](app, cfg, text)
    require(
        sha(source) == SOURCE_SHA256
        and sha(original_ce) == CE_SHA256
        and sha(record_path) == record_sha,
        "Source custody changed",
    )
    result.pop("known_clock_orphan_via_is_not_terminal_open", None)
    result.update(
        status="FRESH_0620_NUMERIC_MODELS_PREPARED_REQUIRES_208_ROW_CE_PROOF",
        source_files_preserved=True,
        native_disjoint_flag_waiver_used=False,
        numeric_resistance_readback_verified=False,
        derivative_sha256=sha(result["derivative_project"]),
        required_next_steps=[
            "Export fresh CE:208defined/193active/15inactive;9 numeric replacements "
            "and6 connector models OFF",
            "Verify all184 other original numeric/state/binding rows and real C3 retained",
            "Configure nine Extended Nets across real physical resistors,"
            "18 external IBIS pads, package Pin",
            "Use fresh coupled extraction; add no extra AEDT series resistor; "
            "no timing or board acceptance yet",
        ],
    )
    with open(os.path.join(cfg["output_dir"], "rmii-0620-preparation.json"), "w") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print("FRESH0620_NUMERIC_MODELS_READY_REQUIRES_CE " + result["derivative_project"])
    return result


def native_main(app, config):
    from System.Text import StringBuilder

    return prepare(app, config, StringBuilder)


# Hash-pinned reviewed definitions are appended below; no code executes until loaded.

BASE_SHA256 = "304371d29595a385f46f2179745e90e022476154120c20c2c3f78d01e447bc90"
BASE_COMPRESSED = (
    "eNq9O2tz4kiS3zui/0OdYi9CxNAY8NtzXAQNcjfXNrCA7dnz+BSyVBiNhaSrEraZif7vl1kPvRDg7tg9T0/YKlVmZWZl5bNkGMaY"
    "0dhhlDhkaN2RPnXPSLxYc991AjK5HgwIj1bMpeTVTxYk9ENKwtWSMt8ljHKfJxEjy8ijAW98/PDxw9BJ/BdKBiwKx+tkEYXtxukF"
    "CcWovXT80Iy6cVwnbhTO/adag0zo/658Rj21jD33A1r/+EE98YXTPj6pk2iVxKvE9nxWJ/4yjlhiL2gQUybmN8hsQUnshyHgka8p"
    "Iz4nQeR4MOTwjx8YdbxPURisiUfnfugnfhTyX8lAzB55jzh9aN1aEwKMBwC0oAwQDyMgLHih7OCJRkuasDWhnp8gs2MtpVQO8yhK"
    "YuaHCSc8cdbED0kChLkLBygLCH1z3AQIiEKXXhDquAtNrPfxg+szd+UnUpZIjOdz5xEJcUIPQCiAx4HvwhQtf9+juEdkxSknQBOZ"
    "dq8tEjseUtePSBglxPEQQQRkMMIBCmZOkK6u1Z8RZ45yShawWrrlmlgYo28JA4qpB+i6ag9Jz8rtv+M9Ou6zoHA6ePX/dJh3MPg8"
    "mJIvNwN4/eLTV4K6xRM/CMgS5jkgpzXgMwwD1UXyTxYOXwT+Y/r8B4/C9CHi6Z+MItDgejyazOyv1tXYmtjTr11QEdIhxqPnnNDT"
    "o3Pv5LR5ejY/b7aOH4+dk9b5YbN9/Oi2To5b87lz0qZHlD6eHnonXstpzt3H0/Pz+dlh2wOKLge/WVPAZX78QODHNCbtllEnRvOk"
    "eXjXvTw8bP7X7NiycezwsNGEN9bsqz2xLu3e1Tec+LfzYbt5eGzU6imGw2YOQ6uZYWg1BQYEOT89NjSy3/qtAnhrLzjw186BNwvg"
    "7f3grda5Bu9Npnb/No/gLI/g5EwggJGTs5T9GVKsUbWP8sDnrXcANzPg0wLw3pWv+70M9rwAe7gLFgBOzlKJX/cHowLsUQ726FTD"
    "Hp3miLatYboyiBiha2ASRnegkV8mo5thP9Mi42r0ZdCzD2+BJjXyZdhP/766tSc3Q3vSvUuHfmm1b7P3Avr4Ng8wmhTm336+mdo3"
    "08+9dASphAW7uSndWfZw1726Sp8+j7qTvj2+S3ECJ/1vQP9fRncwMS5ISzB+CJzCw1GjBQ/tVutEPoB1NnqjiSWejlrf8YR+/ABG"
    "Fk6rMO3mixOsaJ0sKefOE61dyGX9uTBQ4qUawh/m+JySySpM/CW1GIuYqQEzzJ7/RHlixk6y0OiEe4piGopRoIk9GjWw/GB7wE4t"
    "8yvQZMVCbXMa0sWYcloDbZpZqzUW9E0tklvWBUsaopUsrKzwRbyBo40wYkvX4dTUA4AywD/SAeeRi2eBpJbDT9+ou0rA6wnnZ8pf"
    "dSIZCh2QQ+y4qQBxtulGyxg8YGmuge9AKXNA2SroFJX3LPEhtysvXNLpkCpzC0tMhHkH/yRChtTrSsSwQ/M5ZdyoSdwpHUKrbBuf"
    "bRtUxnCYa3uAwVZuPeedbXTXxvcf3d+yFPMbuynMwh6mw5m0/qQsAil7tCymbMFkHVM5paE5QxdrGhAJoJEIovAJfw/CBA6N/EOa"
    "Zfjj5AjZAAcKkyUSlHmznqE3bkJw/RQdsXbCOljojtHN8lWQ6MOc22dw3TDX9CIXwi0noU/geVMmolcOW8FF8IEiMt9qEL4w8oaU"
    "A0hj6rIvNOkKHD1QMohAwuQK4hwzxVUrCiSAvUG8ggF84DSRAyB2o7/C6AVAU+IhfIFDnqyN4h4gRMYEqNTSD52ASz4Ynddh7C3R"
    "jEAoGQIjOIS7K3/LV2LnMlZ6z4kV0OVMIRzSZIi7bQqUBkgRNgSx1YrkoGxiwIy/w5x05yBebs9ZtLR56MR8ESWSRP1UpFNMB0Lv"
    "H9QzyFqsDLF3UlchpBOKIxxSGIEgLMG9EBFJwXqV1U+IAbCQX4gB//2CeBFSE3JvSE2wleBtCmIA0XPj4d6YXPWMh3oRmTFi/hPK"
    "SKA9YMLgiuN8ofHnIGr7aNu6hagnZsZtbSsZGsMnlEnEvMy+7CGIhl5e6FrwYklIF8QpVRQY6MSJGcoHiMBqF0Vy1JG5L46KN5tD"
    "YnuLmwAs+DYQFEe+lD2s9LAJCW6RwWQK3FFQB+MBpYRbgDYC3gDZcgz+KEKXkFVvBv4UDmpLIobH+yboA+64wi8UM68L3oFQs7Lo"
    "iwvUio+4Aw0nBrvtgWNxpUGAleq4CR3c9RyAOCR6dhHPX5tsGJEizQYiwJUUtWBzlmDtQvJVMQ/lBX6PenZ2GO1osRSY09NZARhH"
    "3MfzBRORW2SuYlZIn5z8rNaWWa+KG6M76dl9q3dmb2p4YbpiK5t/2726sbZAfd84JsrMCdFn1s1fLlcJpp/yzEqnnnlA9Djoyb/n"
    "B+6BHFTs9/gVZX2FP8kMrsQSOGuMHB6Kh62kD2GJsTlENUnO2l8hktnCd59DiB7BcpetC9JWmn4N3on5EN3tm31NEycQIJeQ1xYB"
    "i3AqyA0boD4s4RjEmIbngwV2E0ihbeX75RzUCzkDYpcArJy9dPizLeRhlM9VAFHyEJxyteETVq5ObPiHgpf7d29MZ93et5uxoUzF"
    "Q1Hw8dP7Nm/8yr6E3q4t5IJB6uXxZcSFkjxEWtIcEJcm9TGKAuqArdNyh/UGfKoQZ5JWv1LDmlNLZeqFGZY0aOTWb2OrN7Mg6RkM"
    "p8ZD3tSDWeXSK3Phq6T/qKv/9/m6rdSj2ADzKAQ2TOljusN/YAxo1DfX3NA/YyyEpeotcwdCfs/Y7YTRyiPiNBwT+NMnsQwsf+1z"
    "J/CfsHKGHtFhzFnzvLYVQ0WhFkzFQzoueqlJPYHw6aUu/d6ffmxWsLVPfvcmAwiJjYl4TOgv0iCc0pYNFL50Q2S6pKV1gyydWNS3"
    "nrYKL1UjgRHYltFoXrdzLhzep0/FSfPAeZIThNPLmbGwvkfF+z7/AzGiiteyk7JHgwuHQUfSgpjMqMey0ms6WQG2GKSq3K1TSBHl"
    "xHtjs+yaLquTT1mlBfgsUdbQueougNUrZmQl3hTvpo4w2uAUUsaFyYz7g99/f2CrkIs/wrP75qdz59P84a9W+7sYin9vcP/1b3DA"
    "5Or5Q2VMZVV7ueIJecTq9xzEtZDJbHgGsor+AEuTS6u2ErR0EkHP/6QEnBx9x1VLvMtCQ8oc/qDtV+m2IhGVfAtcnvoxA7OLtXhV"
    "nMdiRppz76NZ1yFA1JitmlLyYumNV6VnRWWJhbwQWGEfUAwax6PDaX69wnbccNwDiGcI9x8DP3wiuLMH7Ow/Wu0FffvPLUyh49T4"
    "6RvIhGvsokIxXyHakIhXiBScqv8i4zCFCY4eKCwciUaa7o7l3ptbBYgwPhdeG11wURiZZuugARBDnED7PjPxSFeIWYm1iCgHjo4W"
    "YGVVIUavEaNqGwUR3rEIOJS5HuhvQUFK4nukYFewFqPNCVhqrDBIU6QmCRsGc+RklcB4yjrZysJtE5HoPYRr80WHIi9IvABq+Ald"
    "crMmgiPyb51iDb22pfKhFy41p8BM/wqYX+AI+U9YXWCO6HUkYOaBOycoca7z8K3pu+RW2UVl3lTQYadi+2Gjno9bckZdixa4EIWj"
    "VKBqZdCT5TMoiVZqLW0XkmAMdHKiggAzWXFMBIajGRaU8x6uZEou3mNi1CvmvNqR95iBakYn3TtVDKyEw8Kkk2yCQZrydXBr7QLV"
    "GwJQajdyc4B14F/UB+G92MYiCmzW2SLcBi9/QS4diJTzMx4jh3mQNXFe9Vb1tvI5oA67bEDsz/1qrLo7aKPOVU/RimvLPpyt24bc"
    "9kNb9dqALQCdsVUB0vE8OaEIKqgTPbwieH5lUY4XNgvr1wvqPotwBWxTrhSfKdW9IV7IuB3/yiZkBVhtvfA8Ks3EChqYh09Yyf0k"
    "4wwHqWlgJw8LK8brlmot/uCkhrdaxqakoq6m1eGMYJGw066L+Md+pmveQenUNtIzrPG+MjAtpvF7mI9fRUPWNIRjFyYjR56sYUhZ"
    "aEHlhGRMRzeTnmV3h317OBha9vjrP6aDXvfKnlqTgTUFozUdTGejydS+hYHLgdXXK4MqXPx0sjB1UifU5VvEHRs1UVfFuaTLdU7w"
    "A3W5dzkqGdH9hDuSQZYizkPzHAqRl6OULaRWOyYkSRtooxfFPmYt2tPpc8rTGD+HN7+rg+noqouxcx827bY7E+aoe5ttnlQbOvff"
    "sK2cFlZQe0RdpdQ6kkKC9B3L96axSuafzoxiD+n+otXMJY9LVTDg2peYoNl1veYvxBDLwJj0FfAHyrr/rZThq3GVGsDr0rnKV8C7"
    "npeWKXIVCNi8lJh7wAdZbv+b+qPZaNbKNQXYeVFWUEtvFBYuNusfALKj/KGQ7il+XFRUXbfWN3efrY1ij2CpKISN/DvVaA0GtoxD"
    "1ox19Ip0fEsxdD/ZO6tSQKg8laUd20dqWjeoOHrbyrbgQf6pMt9eMvsh8Uvg/xfh76T4R/ZB0fwTuyBCwAAjvRD7WixrK+jAMa2V"
    "yrYBkiar94LIf432AUX3hmbd2Mp2Lwq9lSuuh2lFrKi9vNtb7VKucfRK2RcWrURVkpsB1iTzdzHAUYqgqKKuhqCfngTsbrXaSyG2"
    "O2WXMAvwdxdNUZoIVSR1F4W7lKi20eTakmKUDvarE2KC1dEQW0pMG4a9lBbJihmkcxLfDuuRJUZT/KczIyyKStiauIyHxW0IIcR7"
    "DBxAUsnmzYIKxID1JvSBpuWMLoEVSIzgpdFuujQw8rhzr38I+3C17MUrPotuODWP8hh745t3YHq/Zn+N3SvfpSGnM7xkYLxG7BlV"
    "AaM/WO5OP4pFscDx42HgruWng1eI4KYip7qmyyt/6Sfm6TGs/O+SABiM2Ppdq8uUc8WEqlX3l95zwjI0+TZDepS21UexHCQus6bq"
    "pPdnp6jyq6U13Y6sY6ACRXEURE9rVSupiDu3lbnDOklqujaSZJ2a/ILauJeOHqx/b6bGvo52P9GNLnu5RGFs9RMbRfK0RbanMJ6P"
    "n68heJ4MuldTkRi1zrK0aGjNIDW6AskPRkN7PLHG3UkxrEbKsP4jqkGYvO8KWbGUBb5D3dwwEe6+2PV9SK9uKPteuhYhb4dIwLRP"
    "C0ByJO3Jvrt1vnlYqr2f4mAcOC7tyWsXlrx1sQVA2FRF1Kti7T0zZb9+x9T2jnfNHe9ifRdg95zcRYU9yPDewk/SEr6DlvC9tITv"
    "oKXR/Om3cmu2Xib4Vy27/W1FFFgVXhuWvl6eXmePUXt3BNm1956a0g2gsp7nbwOJQAXHQvVXJa0TmtGmke8NsPNtPl1Vlk5DW8l9"
    "96R+wI7pFRoMPOQLLdsudc1G39iqsmy1LQgdzzPL57+EKBXtXkeUvyMoeJSOVBYU9JLyjgI2jbMRvDl0flr2JoCBYLSySt0JeKB1"
    "hDccfPEFA6wHlKSbx38owK4OGrKOGXrNMkUDDZP2DQ50OnKQxQKbpaPtcbW+/iirX2MQFbof4zYKsIxIZF9RDPVWjKGG6qGNG2W5"
    "JlblZc16oQNC3+B0yhoaXpFyWDHSEC4HojWzKnR9d49xs7W4jDxZ9a6Vi8WNVewBqeUgTTQiOsbE+vvNYGJN7Z5lD2+uIWLo2ROr"
    "2//c7X0TgcN0cDf4b7x5/uVmAG9uB9Zd+cgq6mIwSZS9UK9TqozLwrZu6dmqadvZUjGtrFHOxYlTJ58FLu9snon6Fj1MOxWdrQqY"
    "OYIkSzZst9Mum+u0OyDKXn7oBisPGC53EVRpMvDR5rG1nZYgOqWeVNqbyhUpYHv/Mrxn40LU+HCzPbxqBr7juyo0olKnACXzWaLi"
    "OYxeQ9sNIvfZjlgM58Z+8R3b5zbos62tso0dg6ptU6rp2VjasEFCMe9U3K00hhufHck2jKsK+NpocjK6vKxLO5O3MGQ0JEYFXic5"
    "PDxoNdW/k7Ps39EpOOpfifhmqnV2RlbhjrqFob97ap3h91KUoScSn0Dhd1h1ZfKuu70DCJLVh3Kq7a/bWPVK+uag+iTL7+C8UV4/"
    "bsacJMwJuQ+81bNeaNpLIuLOfBWhl+J+Q/pNV/qhl7gBAfqbOLD3+J2ZG8VrEs3lB2oa8a+VRIYRfmAmbusDEeKbMs9ZxpgK8ldK"
    "4xS8TNHD/ixjOhuN7c/W5WgC9kMW6cGSyD5LrysSDLQi1m+zSVfkG9pAgZ2kcUIs8UtYS04ofkhysc2AaZOFS44hX6nL+TZe7O+I"
    "2/3iObveryZ0sNwjX+1gAjCCiQNDV7Cg+JlL6bYOkpTd1sl/M5m7sZNeKGfRkkzXcHCWjRnsqvoCg0wTBuL/vPKxhq57WmqJygtA"
    "BQCg8P8AVgE+GA=="
)

READER_SHA256 = "4e6c2fe7d99d6a793d4fa609ac46e2fa53d0f6f8cbe14279a4c0103f3c66b0b6"
READER_COMPRESSED = (
    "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"
)

BASE, READER = load_sources()
