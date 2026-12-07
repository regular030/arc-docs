"""Prepare an isolated regulated-output AC-stress reference, never auto-solve.

IronPython2.7, SIwave2026R1 Tools > Run Script. This is full-load AC-phasor
screening at1MHz, NOT actual converter ripple, a guaranteed worstcase, all input
rails, or an EMI/board pass. The pinned parent is the earlier combined-output
DCIR case. Review project-defined sources and manual2mm observation mesh in GUI.
The equivalent interactive setup was exercised; this standalone wrapper has not
yet been executed in the native application.
"""

import json

RUNS = 'C:/Users/kunshpreetbaweja/arc/arc-docs/hardware/motherboard/simulation/runs'
SOURCE = RUNS + '/c5e3200da9692/p.siw'
SOURCE_SHA = '1e52da6a5d7ba832f9cdae254f8dcade864a2f6827346c418458a404d2311eee'
PG = ('LOGIC_3V3', 'GND', '+12V', 'LOGIC_5V', 'ETH_3V3A')
LOADS = tuple('ARC_RAIL_L%02d' % i for i in range(1, 15)) + (
    'ARC_C_JETSON', 'ARC_C_U29_IN', 'ARC_C_5V_L01', 'ARC_C_5V_L02')
SOURCES = ('ARC_C_V12', 'ARC_C_V33', 'ARC_C_V5')


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def refs(doc, category):
    entries = [str(v) for v in doc.ScrGetActiveComponentList(category)]
    result = [v.rsplit(None, 1)[-1] for v in entries]
    require(len(result) == len(set(result)), 'Ambiguous source identity')
    return result


def native_main(app):
    from System import BitConverter, Guid
    from System.IO import Directory, File
    from System.Security.Cryptography import SHA256

    def digest(path):
        return str(BitConverter.ToString(SHA256.Create().ComputeHash(
            File.ReadAllBytes(path)))).replace('-', '').lower()

    def path(value):
        return value.replace('/', chr(92))

    require(File.Exists(SOURCE) and digest(SOURCE) == SOURCE_SHA,
            'Pinned combined-output source changed or absent')
    app.OpenProject(path(SOURCE))
    doc = app.GetActiveProject()
    require(str(doc.GetFileDir()).replace(chr(92), '/').rstrip('/').lower()
            == SOURCE.rsplit('/', 1)[0].lower(), 'Different active project')
    require(set(refs(doc, 'Voltage Sources')) == set(SOURCES), 'VRM inventory differs')
    require(set(refs(doc, 'Current Sources')) == set(LOADS), 'Load inventory differs')
    require(not refs(doc, 'Ports'), 'Unexpected active ports')
    require(refs(doc, 'RLC') == ['ARC_C_L3_DCR'], 'Passive fixture differs')
    require(set(str(n) for n in doc.ScrGetPwrGndNetNameList()) == set(PG), 'PG scope differs')
    folder = RUNS + '/p' + str(Guid.NewGuid()).replace('-', '')[:12]
    require(not Directory.Exists(folder), 'Refusing existing run folder')
    Directory.CreateDirectory(folder)
    require(int(doc.ScrSaveProjectAs(path(folder+'/p'))) == 1, 'Save As failed')
    require(int(doc.ScrSetPowerGroundNets(list(PG), False)) == 1, 'PG setter failed')
    names = [str(n) for n in doc.ScrGetNetNameList()]
    selected = set(n for n in names if int(doc.ScrNetIsSelected(n)) == 1)
    for name in sorted(selected.symmetric_difference(set(PG))):
        doc.ScrNetSetSelected(name, name in PG)
    require(set(n for n in names if int(doc.ScrNetIsSelected(n)) == 1) == set(PG),
            'Selected-net readback differs')
    results = [doc.ScrClearAllSweeps('nf'),
               doc.ScrAppendSweep('nf', 1000000.0, 1000000.0, 1, False),
               doc.ScrSetSimulationName('nf', 'p'),
               doc.ScrSetNearFieldSurfaceOffset(5., 5., 5., 5., 5., 5.),
               doc.ScrSetNearFieldSamplePointSpacing(2.),
               doc.ScrSetNearFieldMeshingFrequencyPoints(['1000000']),
               doc.ScrSetNearFieldExportDataPath(path(folder+'/p.and'))]
    require(all(int(v) == 1 for v in results), 'Native NF setter failed')
    doc.ScrSetUniformTemperature('100cel')  # documented None return
    require(digest(SOURCE) == SOURCE_SHA, 'Parent source changed')
    report = {'status': 'PREPARED_GUI_REVIEW_REQUIRED', 'solver_ran': False,
              'parent': SOURCE, 'parent_sha256': SOURCE_SHA, 'project': folder+'/p.siw',
              'frequency_hz': 1000000, 'voltage_sources': list(SOURCES),
              'current_sources': list(LOADS), 'selected_nets': list(PG),
              'nominal_voltage_source_amplitudes_v': [12., 3.3, 5.],
              'jetson_current_amplitude_a': 5., 'sensor_total_current_amplitude_a': 3.,
              'u29_input_equivalent_current_a': 11./12.,
              'captured_5v_total_current_a': 0.002699724517906336,
              'phase_degrees': 0, 'uniform_conductor_temperature_c': 100,
              'offsets_mm': [5]*6, 'requested_manual_mesh_edge_mm': 2,
              'gui_review': ['Use sources defined in project', 'Select manual2mm edge',
                             'Record actual adaptive passes/tolerance',
                             'Save settings, then launch only after source/mesh review'],
              'limitations': ['Full-load AC-phasor screening, not actual converter ripple',
                              'No guarantee this bounds emissions or transient behavior',
                              'Battery/wall input path not excited',
                              'Earlier output-copper snapshot, not current-CAD approval',
                              'Source amplitudes inherited from pinned DCIR fixture; '
                              'RMS/peak convention not inferred'], 'board_pass': False}
    File.WriteAllText(folder+'/power-field-case.json', json.dumps(report, indent=2,
                                                               sort_keys=True))
    print(json.dumps(report, sort_keys=True))
    return report


if __name__ == '__main__':
    native_main(globals()['oApp'])
