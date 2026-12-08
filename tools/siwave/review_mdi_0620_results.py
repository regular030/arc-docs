"""Read-only FRESH06:20 native Z0 exports; no Ansys calls or old result reuse.

review(config) uses the frozen pure parsers, not their historical project-bound
entry points. NEW current-project/source/preparation guards are explicit here.
CSV+tagged DP/DN correspondence only characterizes flagged local2D sections.
"""

import base64
import hashlib
import json
import os
import re
import zlib

READER_SHA = "aebda5200bf764b5c90725c3e963ddc759cdd385cf3f669e918d296f04950d96"
MATCHER_SHA = "cdf436b1d1d220979e3e4283cf9420ff85b688245fcf7c5fd19da7ff57654bab"
READER_COMPRESSED = (
    "eNqtG2tz3Dbue2byH3jqXCtN1mvvtklze93Oufa2Sc9xcrGbpnV3NPSK61WjV0Wt7U0v//0AkJRIPWx3"
    "5tzakkgQBEAABEDG87y3gkd7eZbs2Msyz97sqk2eTcdfs4xX8bVgvx6wF+evTvaPzt6xOJOFWFVxno3Y"
    "TVxtWCZu2I9nr08Zjh8/fvT40RFPEgMXitsiLyvpr/JsHV8FI1ZtRMaKMs6qUG7TlJc7vxRym1TBmJ3m"
    "7Oj1qxGTeXItytHjR3IjkmTEjg6P93m52gAx+0WZ/w6I2U0ZV0KyvAQKqpu8/MD4aiWkHLNDmH4dJ9CZ"
    "bmXFLgUSE0fi8SOYG6CqLQcAmHTDPj5nBl8Ul/DIy92YmGVFkleS8RJGp/xKyBHL8opl21SU8YpFvOLA"
    "rOd5yHGcIpNsw+UmiS/r799lntUfKa829UcucVhV7maPHzH4WZd5yjZVmowLXkpRMg2HlLyhFgtuWyYw"
    "i4I0gNvsj21eAYvidiWKir2k5kVZ5uWsM7QzyIJoZuyjAf978/b1j4uj8/D88OUJmzNvv9xmcv/j86fP"
    "nj57NonE18++mu4XYxnfgGzOXr766eTw/CXoB4AeL46eh6+OX4aTg4NXLz5C/+ni/Ax6qm2RCF+RUbAn"
    "zAs9+BvVb4m4YmtY6gKWkvne4vyFN2Lev/EZUEekOs7fY/vb97oVh1H7G2w+9YLHj+D/F4vD48VbmPVC"
    "Teid7wrhjfTHqajq9xO+E2X9dVZxEMebHFSXvWd+mga9Xb+4XYss6h/TdLRGwNqJiGcrwfx8k8q+jmNx"
    "HXM0Qub/nfqXjx+9Onwffv/yZBF+98v5AoU6PVA/atkisWal+GMLau5f82QrRiwFcwHVDrSGxGtScerU"
    "TfhT8hj07B22kj75ZliDd8WzPItXPPEL0HKDrxTVtsxA18fYOs7yMl1xKXzTUAqe4EvdwC8lfROSwMaf"
    "ZxWPMxFR14iVeV6ZWTQvYA0CRDlv0zKyGmiYoc2SBJvPzXhQGmoaS1xRiR7O111PkBMpCkDpvQHUTMgV"
    "L8DLKBfH5CoHNQoc3gsyesNGFIMfqRwZ6fmN6xjLDZ8+feZrLORgAWum+fbKS9BsLpmsQHiptUg3G3B4"
    "7Lx0Vg5/LpN89QEmUCNQ5pE/Ofjq+dOvnwUupF5+GtBCQohg6Ae3WUlqW4AzFD6Nc7lX/RtxqxkPbE3k"
    "UcilFK44ZPwRpWEU4kpU2KJA3IU7YN8o6G/mzNV8ENMiLaodrmUO2whCRXqRvL8sWHT0LfG1KEkAC0IF"
    "qEY4GRKgVQIJXG14dgUURFvY9K6Ic0NGswHQl7itRkxkqzxCwLnaZCIB38L3ttV67/mejK88VMDmS43X"
    "bv8nUHSAPqYxtve/H/+qmEyfTgm5fnXW8s8Gj4eIvJnCZzUbzNBlXu3uyx3s19BXy8vuVHoPvS1DIEBb"
    "hfSgTy1VQlocTSLdAh7biuYwRe0Xip/lyHzWfCwtDySvwzK/kT7Cmjlg9z9LMdjRYt+TfC3Y2++P9mS1"
    "A3PEeAnnh1CG8es8JrG/2U0RmxkDOsALOaZAgiiDSdDB3YwghhFJhNsUkKZ+FQht2hE4tiSX+IwB5nue"
    "SFA8/TjQWk5OIQZLQZnblOPPCvddaLuIl00jOAGFftZxDivU7y+8L3p8A/TG4B8n9kyMw/6m8GPXcng0"
    "xR7I65gXYJKRD2BBPxigmrNJt08A2wOYXWk1okJf6Y4YQOKQtrIIE8mwVIxzQI+q1hHFgV9m1bz/IGE6"
    "NDWhWEQ6QwO8lgh0/7xFuCaCopwRRjm/lfQ384I2SfmN4cLzxr9D5OHTREFrImq05IWqRzLr0Yi/QVA3"
    "8vo1gmcQ2ec3wcC6oKIbehCsCwWtNH0vdpI7MkuCfZD2oVBmD9OrHlWwV7Rew58y2FcgbQBBgZsvIbeA"
    "/YbxNTzYfQs6qFc2MfasRpNhVsCfxpCdAf6haUBGSvFgG0RJwkORbYd2D1CJ/nXSDhQ7Gydpcj5wb463"
    "QSiMzBwf6vJHILhm+HJxQOul4nRXyjojXSf8CvbUvYpfgofbkI/1evZlxBZgiPAU4uCJgwqS3YSXVzUu"
    "RrgaJKu8jKSlf5hPxFkkbsk7o8EJSgYx9iGiJzMwlKmt7oYSd901XRQu/MPwjCyTDf/Mywz3HqD1XZwn"
    "FOR7QQ02ITDMmkYu1nuFBKM9a0zQJfMyzzFGvrmYLjEKeBVLiRtWQkmQBU9hHYlmneS88m9VsnWLlOHw"
    "L2fL5X1CgF2TdBqz4nEsM57510HtI3VrnK2xFZFfI3I1MdJ2itWELAb/qXmFpbgEKnv5u4WF38Hv7RSe"
    "8PtxxKI6f5prrPcR/JF9yw6IwGbst3PdBImLj78f2R6D1DaARw1F6ncwPpjesWCxSez2G+TItapVAEbI"
    "A8F6IT6JwT7LwXUknTXG6k73Z9fxedogIepSit0DUmFqPNMa2geQiUr3T3r7lfYoiGkvBGVaYZoC0IVa"
    "ql4wYMkA0Tr2AtWCDEFiAPuxD6iWcViIcgWpHQDWbb0UiqsUwEKw3Ktqo6ggFd3sihz0fwrrTZTjy24S"
    "tHB86qyWLny1vAuI0hi35USojoFCxD4JWQVkwRjNlhdatksCoW7jtcD3QzcuDTlSeAna27AUidI9oKF8"
    "CAblgppJoZVeW9uzZq1fCQcU0VIk+DsaADCaRM8hIO3zYKmuQs2LTjkMw8HQUNhQ43SbhgaFGo5LHTej"
    "R+yD2M0Tnl5GnJUzFIirc8th/Px2AD+//X/gT/IMU6S/jL+r3b1zfHKbgsHscHgJ9JeT+DUQ+s3uBPsk"
    "NGbptXLZIKs8LRJRidCwUZQ5Fn8BWgX6Tr5IPpSd44Yo/aawaYwDg5gwxI0lDFFka9tqGvCxC9OA4OeY"
    "tlvI4egjibMP5h0cHZVi7HxOjf0XdFXxKhXVJo8aUnCLk5twJWCzXJc8FTY5GN9h24WH/WCQsaS9E7ZG"
    "0U3eNCh6+7sgVRm4Aa2jQ6bDwzpMtKcOxrJIYkjOO6mEQ+CcZnwYzzB7l2W1buOuWPqk0mFV7dSQlNgA"
    "bbfY9MmGe2eA5ZntiVzmkJMNzJeAXuL2VvEr0pURRJlXI8arqpT21E0rJuX8apzkN6L0IdSJ4lXlK3iH"
    "SwBSAWOcUrDIO/keGDrW3GW58swATIIQnvIb5m1KsfY6qoLjADPN2aMejVob8fgN9RcweBl0KcWJVXzd"
    "3Ya0YRhsfyrhz8hEPBWeoGixLoV6pL4+tfPwBlHfimIFrwa42JssO1zXVJbeENMd1bzbdnpyV6K0Xrkq"
    "woWrNl5wz4y9mj5kY4NzIneXOl9+qOfoTGA5hKBH2aHLUfWWw8JZBhdKbSUtmzCr59jE0FI+SLj3CtYR"
    "WFcd7lMFd/igzt+jTNZO0vVC0nFDLTMq8sLvWxqspJqFaVUCHfMh/XAl/ABF6R9gSNcJf4+6VHG1Ay+k"
    "CctaDp+w2vS3chovu5QFeATQRnSBKb1/ju8JBpPeN/h6Ra/f4ivWSuDjC++LT3i20BOdIgUjxMGe0Due"
    "QP7T6w199GuHKSwE/QWWvM8/cycLugUVPBn2Vfm+ewCmT4znJqwJ7ObxWojILrjoZioFtU8ycG11Py0l"
    "CIKOwktBpxn6FA7rNECZCbzadZN28pzQIQshVfpMCfH0QGfOYIBUtKurNAeUjFAm5A6zoz4iS9U1kjiN"
    "K0kHICISkcmNNT20UbXyrA+Q7Y6op5VS6flojJMwxZVIAcmfHg4FBVIYPATE0BYenxxr8mYeoqYpMH2D"
    "p32g6Hv7VKP9Df9+5nVyM5wODB0PipamYH1nbTLJVzyxzs3wqNU5WaWYzXxEcYnaZs5HdenZRyo7EZx7"
    "QlUfHdTnsTSz1seeOi0xIm5jWUlixZAQS4zR1eig/zzBGTpUtgWg+vwRj5fm7ZNDNQNsGXScNNenSKq1"
    "NbE+QmsOumdDDNFJL+Q2v1NKRYy5RXknPMIxw9mSUm7QIkfZbV1HZEKfYUmtbm6WlORVqC6phFEeghWH"
    "clsUyS5M+WoDyxSiKiHesM6WdJaE+JD07qnawP0d43P0pZk5U+0Xnm4JKfdaDjkD63BewQdjcC4JXwlf"
    "m8O+F4xBaspQ7Ksmjv2/xrtKQzd5wKdApND2BIaYlgoaOrCoqEqJNZpLibUhMxw03GJXiSXEVsNtYxTY"
    "OmIdc9MzDdIDgOqKQnOAXF9KalPTlSwRRruah9uFWoiAyv5WF5b8+ntUIZUOUkOlGo7ET/P6noMuJbTk"
    "eynAt2KoZm45aHYNwXjFC32ofegbp1tV4Q5RQqCLzXUhe25NmsYIYLZejBNZlXGBPjUYHhTWB8yKTudg"
    "OudlFBZgYK2iAfXCbh7d8FKEeRmJMgSjLvNrnvSBrrdJgtt/lokk/AN0E6u1UR9kuc3COFLhT6gXU4bg"
    "VUoOq41EX4sMaz6ufboVD30XzdhyyK95nKiAs137sLc+FR+jjqC9gUI4ITLqYq3npBk0Bi9iKb1xNjqE"
    "brnJ3rs6reL/nWfz9nUFAHLO6HvunwBI59yJ0lgkG2Nw5FAlvHeHU3fcbek7FE7EvLnIlNT3ljSyngKa"
    "uVYw71wz6AFWu5mGVDcn+sD0tqbhtI63AYP+g0z7NhIKqo2kdkKtCyzNDVCvgxmN/AIlvzQHK9o3QqwX"
    "oyilq1s9XgfrYoNeDs+EIJACw/AblCMGsYuExaRbhIE6RsKgsgGh6HJiH8F4Z7RFMl6xNJfVZIruLYlX"
    "cWWOlEj/NE29O4kb46IWW9tb0NxXtMggQbdIs4k63iINvDnXIiJq4A4hJG9HiA1ipxpAxKBpO/TMnP3j"
    "LrPtPxQzBkDlv/oGzsVkaXJ15WvGFdgu6NMYDM88yfl4bTtRG3vvSlgq1NrgWzp+v3eBCIoUkTopYVbu"
    "RdcxqdvvYR4XjjqVOtHlyiZucKnUCYmkyVSS4rWJ7Hcvf9G1IH6I67ZZNW/oG7VRlrKaHlDfnP5ezKad"
    "87yEy+pLG2bvy1kbxuw5qzzZplmYCo6n1TK8hlbc7Obtra5HjPc7HkeiD/E+91mCicVpqpYZt+IVpEjH"
    "CJ2QsOcqn7o236WqRZEJQwpoF+U1xPOXu7DaxDK0hrqJRL6tim3V8peqMcSb5dZFD9Xaa82qa9CeMeU3"
    "uqaSLT0Cg9DjnMo9eImSbttj4k9AwwuxjlSWR3crzdzw/To8ers4PGf/VR+L90cn5v3nt69PT36BL2AQ"
    "i8gQEcPcr8PvXp4evv0F3MSBnampm5tyvI5oijXm4TdDlzdpi1Q3N4kB30fBjaNtWkj9rw5GdPYNxjMd"
    "USkg/CB2co6rEGDQg/eoxrRTmyuYXtC6AkNomsSp95821GkT9Fnm7v16EJ5CuPtuEYJ0jkkOVrHpCbPI"
    "vfc4/8OMXfcEKhj1jdT9CUXMGBNSx7/ZxX9a8U6EOGJDptVC86nlL1yRdv1Co8MqTquptENSkhrK6vuT"
    "wx9+WByHJ6+PKEk4Y54rJGN1iGt50To/XHZW2JqduO2dXmXkzT8XaKqP1BPS3Qm8Q6GOK8xhJ1kQOd7J"
    "VDdXF7PJdNk6SKV7RSNV8LJuFGlGiCzgRJcJ7Lrvsk9CWBiDtOi7k0VHNvW5ZK8MetAcnp3hv84YELGh"
    "zC1P3CVjrX6duM/Wps6yt+KDxmDOF+/Pw7OjF4tXh2esVaHtJXhob+hQ7Cjp/wCPuPDa"
)
MATCHER_COMPRESSED = (
    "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"
)
PROJECT_TAIL = "/runs/z8c2709cdc9aa5/p.siw"
SOURCE_TAIL = "/runs/n88e66b1762e87/p.siw"
SOURCE_SHA = "2d81b31ca507537e71096bdd306a5f42567e21c7bd113d480eef152574a9abcd"
RAW_SHA = "851a95eac50d6ab306f46425decf77a25b8af09b8cec050b2f2b4ba4423fcc36"
COMPAT_SHA = "6920e9b7be7e41270a6d9533a9099d8d34348af8b5977a625f8311496567860d"
SIMULATION = "d8g0620z"


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    require(
        os.path.isfile(path) and os.path.getsize(path) <= 20000000,
        "Missing or unexpectedly large native input",
    )
    with open(path, "rb") as stream:
        return stream.read()


def canonical(path):
    return os.path.abspath(path).replace(chr(92), "/").rstrip("/").lower()


def execute(source, namespace):
    exec(compile(source, "frozen_mdi_pure_parsers", "exec"), namespace)


def load(encoded, expected):
    source = zlib.decompress(base64.b64decode(encoded))
    require(digest(source) == expected, "Reviewed parser bytes changed")
    result = {"__name__": "arc_fresh0620_pure_parser"}
    execute(source, result)
    return result


READER = load(READER_COMPRESSED, READER_SHA)
MATCHER = load(MATCHER_COMPRESSED, MATCHER_SHA)


def summarize(csv_text, hotspot_text, html_text):
    flags = READER["inspect_csv"](csv_text)
    candidates = MATCHER["hotspot_candidates"](hotspot_text, READER["NETS"])
    matched = MATCHER["match_records"](flags["records"], candidates)
    parser = READER["Tables"]()
    parser.feed(html_text)
    parser.close()
    long_cable = sorted(
        [
            r
            for r in flags["records"]
            if r["net"] in ("KETH_TX_P", "KETH_RX_P") and r["segment_length_mm"] >= 1.0
        ],
        key=lambda r: (r["net"], -r["segment_length_mm"]),
    )
    targets = []
    expected = ([19.17883388, -176.52819406], [21.20719406, -176.52819406])
    for row in flags["records"]:
        if row["net"] != "ETH_TX_P" or row["layer"] != "inner_layer2":
            continue
        for begin, end in (expected, tuple(reversed(expected))):
            error = max(abs(a - b) for a, b in zip(row["start_mm"] + row["end_mm"], begin + end))
            if error <= 1e-6:
                targets.append(row)
                break
    return {
        "csv": flags,
        "DP_DN_match": matched,
        "native_html_tables": parser.tables,
        "long_KETH_positive_leg_flagged_sections_mm_at_least1": long_cable,
        "source_mapped_internal_TX_positive_leg_current_matches": targets,
        "long_section_is_not_proof_of_uniform_cross_section": True,
        "complete_normal_and_flagged_profile": False,
    }


def review(config):
    project, source = config["project_file"], config["source_file"]
    require(
        canonical(project).endswith(PROJECT_TAIL) and canonical(source).endswith(SOURCE_TAIL),
        "Only actual fresh z8c270/n88e native paths allowed",
    )
    require(
        re.match(r"^[0-9a-f]{64}$", config["project_sha256"]),
        "Independent observed current project SHA required",
    )
    project_data = read(project)
    require(
        digest(project_data) == config["project_sha256"] and digest(read(source)) == SOURCE_SHA,
        "Current native model or pristine source hash differs",
    )
    root = os.path.dirname(os.path.abspath(project))
    source_root = os.path.dirname(os.path.abspath(source))
    prep_path = os.path.join(root, "mdi-dec8-preparation.json")
    prep_data = read(prep_path)
    require(digest(prep_data) == config["preparation_sha256"], "Fresh preparation SHA differs")
    prep = json.loads(prep_data.decode("utf-8-sig"))
    require(
        prep["source_native_sha256"] == SOURCE_SHA
        and prep["source_raw_odb_sha256"] == RAW_SHA
        and prep["source_compat_odb_sha256"] == COMPAT_SHA
        and canonical(prep["derivative_project"]) == canonical(project)
        and prep["source_native_preserved"] is True
        and prep["source_compat_preserved"] is True
        and prep["full_original_RLC_count"] == 199,
        "Wrong actual current scan-preparation/source provenance",
    )
    allowed_csv = os.path.join(source_root, "d8g0620z-flags.csv")
    require(
        canonical(config["csv_file"]) == canonical(allowed_csv),
        "Use actual fresh operator-exported flagged CSV",
    )
    native_root = os.path.join(root, "p.siwaveresults", "0000_d8g0620z")
    assets = {
        "csv": config["csv_file"],
        "hotspot": os.path.join(native_root, "ImpedanceHotSpotz.txt"),
        "html": os.path.join(native_root, "ImpedanceHotSpot.html"),
        "configuration": os.path.join(native_root, "0000_d8g0620z.cfg"),
        "segments_z": os.path.join(native_root, "SegmentsZ.txt"),
        "segments": os.path.join(native_root, "Segments.txt"),
        "traces": os.path.join(native_root, "Traces.txt"),
        "statistics": os.path.join(native_root, "StatisticsTraces.txt"),
    }
    data = dict((role, read(path)) for role, path in assets.items())

    encodings = {}

    def text(role):
        asset = READER["read_asset"](assets[role])
        require(asset["sha256"] == digest(data[role]), "Export changed during decoding")
        encodings[role] = asset["encoding"]
        return asset["text"]

    result = summarize(text("csv"), text("hotspot"), text("html"))
    result.update(
        status="FRESH0620_NATIVE_Z0_FLAGGED_EXPORTS_READ_AND_MATCHED_NO_ACCEPTANCE",
        project=PROJECT_TAIL.lstrip("/"),
        project_sha256=digest(project_data),
        source_native_sha256=SOURCE_SHA,
        input_raw_odb_sha256=RAW_SHA,
        simulation=SIMULATION,
        preparation_sha256=digest(prep_data),
        source_assets=dict(
            (
                role,
                {
                    "file": os.path.basename(assets[role]),
                    "bytes": len(value),
                    "sha256": digest(value),
                },
            )
            for role, value in data.items()
        ),
        decoded_text_encodings=encodings,
        reader_sha256=READER_SHA,
        matcher_sha256=MATCHER_SHA,
        solver_called=False,
        source_or_model_changed=False,
        board_pass=False,
        timing_pass=False,
        hardware_order_approval=False,
        limits=[
            "Flagged local2D sections, not a complete route profile or full link.",
            "Preliminary JLC Dk,DF0; zero-thickness physical mask omitted.",
            "BothP/Nleg multiplicities are retained, not independent channel counts.",
            "Pad/fanout extrema do not set a global trace width.",
            "KETH long-section uniformity must be checked against current copper; "
            "preserve cable-side isolation.",
        ],
    )
    require(
        read(project) == project_data
        and read(prep_path) == prep_data
        and digest(read(source)) == SOURCE_SHA
        and all(read(path) == data[role] for role, path in assets.items()),
        "Native source or result bytes changed during review",
    )
    output = config["output_json"]
    require(
        canonical(os.path.dirname(os.path.abspath(output))) == canonical(root)
        and not os.path.exists(output),
        "Review output must be NEW direct scan-folder child",
    )
    fd = os.open(output, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0))
    with os.fdopen(fd, "wb") as stream:
        stream.write((json.dumps(result, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    print("FRESH_Z0_REVIEW_SHA256 " + digest(read(output)))
    print("FRESH_Z0_FLAGGED_RECORDS " + str(result["csv"]["flagged_leg_records"]))
    for row in result["csv"]["per_leg_layer"]:
        print(
            "FRESH_Z0_LEG "
            + row["net"]
            + " "
            + row["layer"]
            + " n="
            + str(row["flagged_leg_records"])
            + " min="
            + str(row["minimum_flagged_record"]["impedance_ohm"])
            + " max="
            + str(row["maximum_flagged_record"]["impedance_ohm"])
        )
    for row in result["source_mapped_internal_TX_positive_leg_current_matches"]:
        print("FRESH_INTERNAL_TX " + json.dumps(row, sort_keys=True))
    for row in result["long_KETH_positive_leg_flagged_sections_mm_at_least1"][:8]:
        print("FRESH_LONG_KETH " + json.dumps(row, sort_keys=True))
    return result
