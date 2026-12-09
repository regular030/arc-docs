"""Import ONLY the independently qualified21:19 source into a NEW pristine copy.

prepare(oApp, compatible_archive, NEW_runs_n8_directory). Uses the exact reviewed
import machinery; no old-copper substitution, material edit, model edit or solve.
Initial topology flags are observations; a proper close/reopen is required before
the separate strict MDI scan preparer accepts all eight nets as non-disjoint.
"""

import base64
import hashlib
import json
import os
import zlib

RAW_SHA256 = "5b3e05ab701d9463ffd323d624515240ca883209dbdf49831f0404e838f6a773"
CAD_SHA256 = "ea6f95de8f994c62a6e3f3cfe36a2379c793295e50bef498c5bb3c53129160ad"
ARCHIVE_SHA256 = "98b3142df5dd5aed1e4f71f08ec47a842cc0f3fdf3196f6905866ec42ffc18c7"
ARCHIVE_BYTES = 522765
STATUS = "PRISTINE_2119_IMPORT_VERIFIED_NO_SOLVE"
MDI_PINS = {
    "ETH_TX_P": [("D4", "4"), ("R36", "2"), ("U10", "1"), ("U9", "21")],
    "ETH_TX_N": [("D4", "6"), ("R35", "2"), ("U10", "3"), ("U9", "20")],
    "ETH_RX_P": [("D4", "1"), ("R34", "2"), ("U10", "6"), ("U9", "23")],
    "ETH_RX_N": [("D4", "3"), ("R33", "2"), ("U10", "8"), ("U9", "22")],
    "KETH_TX_P": [("RJ1", "1"), ("U10", "16")],
    "KETH_TX_N": [("RJ1", "2"), ("U10", "14")],
    "KETH_RX_P": [("RJ1", "3"), ("U10", "11")],
    "KETH_RX_N": [("RJ1", "6"), ("U10", "9")],
}


def require(value, message):
    if not value:
        raise RuntimeError(message)


def execute(data, namespace):
    exec(compile(data, "reviewed_import3575554d.py", "exec"), namespace)


def load_source():
    data = zlib.decompress(base64.b64decode(REVIEWED_COMPRESSED))
    require(hashlib.sha256(data).hexdigest() == REVIEWED_SHA256, "Reviewed import code changed")
    n = {"__name__": "arc_2119_hash_pinned_importer"}
    execute(data, n)
    values = dict(RAW_SHA256=RAW_SHA256, CAD_SHA256=CAD_SHA256,
                  ARCHIVE_SHA256=ARCHIVE_SHA256, ARCHIVE_BYTES=ARCHIVE_BYTES)
    n.update(values)
    n["BASE"].update(values)
    return n


def inspect(doc):
    result = SOURCE_INSPECT(doc)
    endpoints, flags = {}, {}
    for net in sorted(MDI_PINS):
        pins, parts, refs = [], [], []
        require(BASE["boolean"](doc.ScrGetPinsOnNet(net, "ANY", "", pins, parts, refs)),
                "Cannot inspect new MDI endpoints: " + net)
        require(len(pins) == len(parts) == len(refs), "Misaligned new MDI pin arrays")
        rows = sorted((str(r), str(p), str(v)) for p, v, r in zip(pins, parts, refs))
        require([(r, p) for r, p, _ in rows] == sorted(MDI_PINS[net])
                and all(part for _, _, part in rows), "New MDI physical pad map differs: " + net)
        endpoints[net] = [list(row) for row in rows]
        flags[net] = BASE["boolean"](doc.ScrNetIsDisjoint(net))
    result["mdi_endpoints"] = endpoints
    result["mdi_disjoint_flags_initial_observation_only"] = flags
    result["source_revision"] = "2026-12-08 21:19 export"
    return result


class ImportGuard(object):
    def __init__(self, app):
        self.app = app

    def GetActiveProject(self):
        return self.app.GetActiveProject()

    def ImportOdb(self, archive, control):
        result = self.app.ImportOdb(archive, control)
        doc = self.app.GetActiveProject()
        require(doc is not None and str(doc.GetName()) == "pcb",
                "Import did not activate the new pcb step; do not accept an old p project")
        return result


def prepare(app, archive_file, output_dir):
    result = REVIEWED["prepare"](ImportGuard(app), archive_file, output_dir)
    result.update(
        status=STATUS, source_revision="2026-12-08 21:19 export",
        prior_0620_copper_reused=False, prior_1454_copper_reused=False, prior_1654_copper_reused=False, prior_1734_copper_reused=False, prior_1938_copper_reused=False, native_geometry_repaired=False,
        material_qualified=False, native_mdi_scan_completed=False,
        source_contact_audit="fresh-source-change-audit-2026-12-08-d8l-2119-5b3e05ab70.json",
        required_next_checks=[
            "Properly close/reopen this new saved source before topology readback",
            "Prepare a separate2119 material-qualified localZ0 derivative; all8flags must beFalse",
            "All199 imported circuit models are preserved and are not numerically qualified",
            "No previous impedance or waveform result belongs to this changed MDI copper",
        ],
    )
    with open(os.path.join(str(output_dir), "dec8-import-readiness.json"), "w") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print("FRESH2119_PRISTINE_READY " + result["project"] + " SHA256 " + result["source_sha256"])
    return result


# Exact reviewed definitions appended below; only current source identities are overridden.

REVIEWED_SHA256 = '3575554d45a2756e31f873424ba7e8288998d9e82d8bbcb665365397554894c6'
REVIEWED_COMPRESSED = (
    'eNqtvFmT4koWJviev4KJ6YcIU2agfamyfACB2IQEEiCk23cwrUigDe2ipv77uACFiMzI6pq2DrNMtLif7/jxszruvLy8cImdujD5'
    'DxTuhXrmFXbPC+IoyfqJbUaFndT/7NmVbma9yEjtpLCtXlZGP4LIsv0eK+A98Jnp79++xYkd64n9Gg3i+Hsvj/1It2zrYEZBDMga'
    'vn3QE9MF9L/3hLFySPIwPYT0wfIAThYl9dv7NyHqpZEPMPuBntmJp/t9M4rj5v4GZ7p6eLTT997GtXuxW6eeqd+ZMKMwvJHpeelj'
    'GH7dS2Pfy755YRbdhwAeAd67gRRekuWAgsSz6T97RpS5PTCCXjPwBPDe00Ort5LG8ljajUffv4U2YK2nm6YdZ83bFLQEvU091k0P'
    'YKc9gJ96vh02SJaX6mDU1ntPTLyjF+o+wlC920C+JbZjJ3Zo2mkvyNMM0Al0L/zeKz3AQgg4zFyAFNplP/DS1AuPfT3JPMczgUh6'
    'H53fv728vHz7dp+unqGnNom3d66eur5ntLenNArb6yhtr65Ni28DiZ3OduODPB2gBNn72XshGRS2GYMybMrGEZSCddJiCAzTGZhh'
    'LNrCcAyndYc2CIaidBIlHBpDEJwhCZKiSdh6+aA5VDdjGZAkUAzDyW/SQHmCoQlEZwhbNwnYInUDg0kHJ3GUsGzTAXRRwgAgMGPQ'
    'pm3CBGygDmrgho7jKOaYJka+fGMHoyd6Do3btE6gJoLrjG5ZpA2jNKHDlsM4NmyYFIEaJLixcIOkKBi2URpzbBxmUAaDGdJ4+TYc'
    'yM9yMCydtCmcsUgKpmiHgRHCIHQSAc0BcyZCEojjgPHbuG0bFGaRFqLDjmlQDAMkglp3gvxMGB9my5UobcajgzTmGoG8fuuBvxcW'
    'efneXsHd5dNTtLvEuku8uyS6S7K7pLpLurtkPi47smiHi3a46FODDhftcNEOF+1w0Q4X7XDRDrejhXW4WIeLdbjYU9sOF+twsQ4X'
    '63CxDhfrcDsCeIeLd7h4h4t3uPhTtw4X73DxDhfvcPEOt+tFdLhEh0t0uESHS3S4xBOFDpfocIkOl+hwu6Zkh0t2uGSHS3a4ZIdL'
    'drjkE7EOl+xwyQ63e091uFSHS3W4VIdLdbhUh0t1uNQT3Q6X6nC7h3SHS3e4dIdLd7h0h0t3uHSHS3e4dAfRwQodgtAhCB8I/Md7'
    '/uM1//FWQroruLt8eop2l0+98O6S6C7J7pLqLunu8oNtqSPbWb/UWb+EPjXocDvrlzrrlzrrlzrrlzrrlzrrlzpanfVLnfVLnfVL'
    '2FPbDrezfqmzfqmzfqmzfqmzfqkj0Fm/1Fm/1Fm/1Fm/hD9163A765c665c665c665e6Xp31S531S531S531S531S8QThQ63s36p'
    's36ps36pa9pZv9RZv9RZv9RZv9RZv9RZv0Q+EetwO+uXOuuXuved9Uud9Uud9Uud9Uud9Uud9Uud9UvUE90Ot7N+qXvYWb/UWb/U'
    'Wb/UWb/UWb/UWb/UWb/UWb9EP0F0uE9XHS7T4TIdLtPhMh3u/KPtFoEP8PPNpzfo8w32fIM/3xDPN+TzTTOSt3t+w4rLJqmVx6Mu'
    'D7GFJFutkCt6vYgFZgd9XFDSa1+lK35/LkqXQZGiSiYWcoFEylCsjEfsjSfw1qLaK858YZ5IFO73mcF8AQgH4sudLExhmFZoAZ8t'
    '0cFRZocDjx2M3d3O2leGy0w8bZ56Bo8dIxav4wEeu3Mqx4VijuBqOLOHfXKzdF17wdXHYSSS8wfZ1C376Mo57+rtkaklGc/Y/hzH'
    '9kmpo1RdUJ54zTxhw/ZDoh9nnpTi2wmSGtdaCtYr5OTOrLMzTgskCuNRoBrrB1loOCCIJWyxe/PsaZRNifVYmlPZgt4gZ9fDN36w'
    'n7pZKM3nI449YVlIH5fGIDxOp2zNbvN0QG8m7BJ2r+PzbHa0HmQXtW9MOFU13HixZ/zxXMAvR+eMbSxIrvr9AUfRmyEQrnws63wd'
    '7RAGPy+4o2xvqRrKtu5xMTEXTpFtoZIAkPaD7JwyriNzP+znxPw820gw4bOD0HTWBbSYGi6dL9cMhm9zWtqFMlEViyW29jAolIaF'
    'UwRL1hVzVVpZW+Q63gyKpCVrrzmYmK3LWUnNqHq3Yi8n3bWnYwPyz0sDZZzTTneMgRLBWbJcBZEx5jwFmzABb470NTWcqZrDEGQG'
    'c+NkhOTqgywbKK5eYszV2CtLIYZH3Hk0WSwulwvjFHuK49Y4nVEkds1HDn4dzY6jkTj1RPbkXPhSdaorqP2c/JRQKlVv/EmrCWtM'
    'poz9GmMCIxMzFCENN1fQnKIuWphNqisMFZo7HDIqpVl4uIZ9bG0VSqHnYBbDCcWbgmySprJHlON8JWT6g+yIISEn2UdONSPJLBGr'
    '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'
    '2nz7/wCVYehT'
)

REVIEWED = load_source()
BASE = REVIEWED["BASE"]
SOURCE_INSPECT = REVIEWED["inspect"]
BASE["inspect"] = inspect
REVIEWED["inspect"] = inspect
