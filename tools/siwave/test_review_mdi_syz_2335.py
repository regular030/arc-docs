"""Finite eight-port parsing, physical endpoint and fresh-custody guard tests."""
import copy
import math
import pathlib
import subprocess
import unittest
import review_mdi_syz_2335 as m

def text_network():
    names=[x['name'] for x in m.expected_ports()]
    lines=['# HZ S MA R 100']+['! Port[%d] = %s'%(i+1,n) for i,n in enumerate(names)]
    for point in range(1,201):
        fields=[str(point*1e6)]
        for destination in range(8):
            for source in range(8):
                value=.01 if destination==source else 0.0
                if (destination,source)==(1,0):value=.8
                if (destination,source)==(0,1):value=.7
                fields.extend([str(value),'0'])
        lines.append(' '.join(fields))
    return '\n'.join(lines)

def valid_records():
    config=dict(source_file='C:/Native/runs/n8aaaaaaaaaaaa/p.siw',derivative_file='C:/Native/runs/ethbbbbbbbbbbbb/p.siw',native_solve_completion_observed=True,source_sha256='1'*64,readiness_sha256='2'*64)
    imported=dict(status='PRISTINE_2335_IMPORT_VERIFIED_NO_SOLVE',input_odb_sha256=m.RAW_SHA256,cad_sha256=m.CAD_SHA256,actual_import_archive_sha256=m.COMPAT_SHA256,project=config['source_file'],source_sha256=config['source_sha256'])
    ports=m.expected_ports()
    for port in ports:port['terminal_net_readback']=dict(positive=port['positive']['net'],negative=port['negative']['net'])
    record=dict(status='PREPARED_GUI_REVIEW_REQUIRED_NOT_SOLVED',simulation_name=m.SIMULATION,source_sha256=config['source_sha256'],input_raw_sha256=m.RAW_SHA256,import_compat_sha256=m.COMPAT_SHA256,fresh_import_record_sha256=config['readiness_sha256'],derivative_project=config['derivative_file'],full_original_RLC_count=199,disabled_passives=['RLC_%d'%i for i in range(199)],reference_impedance_ohm=100,normalization_is_measured_trace_impedance=False,selected_copper_nets=['Net_%d'%i for i in range(213)],sweep_hz=dict(start=1e6,stop=200e6,step=1e6,points=200),source_snapshot=dict(disjoint_flags=dict(('MDI_%d'%i,False) for i in range(8))),ports=ports)
    # Actual reviewed remove_passive_behavior() returns structured dictionaries.
    record['disabled_passives']=[dict(display_entry='Part R%d'%i,native_reference='R%d'%i,element_type='res',return_codes=dict(cap=3,ind=3,res=0)) for i in range(199)]
    imported['source_snapshot']=dict(active_circuit_elements=dict(RLC=[x['display_entry'] for x in record['disabled_passives']]))
    return config,record,imported

class ReviewTests(unittest.TestCase):
    def test_row_major_eightport_orientation_and_complex_reflections(self):
        names=[x['name'] for x in m.expected_ports()];network=m.read_s8p(text_network(),names)
        self.assertAlmostEqual(network['matrices'][0][1][0].real,.8)
        self.assertAlmostEqual(network['matrices'][0][0][1].real,.7)
        result=m.summarize(network)
        self.assertAlmostEqual(result['channels'][0]['S21']['max_magnitude']['complex']['magnitude'],.8)
        self.assertAlmostEqual(result['channels'][0]['S12']['max_magnitude']['complex']['magnitude'],.7)
        self.assertFalse(result['impedance_or_link_pass']);self.assertFalse(result['TDR_run'])

    def test_wrong_order_missing_frequency_and_nonfinite_rejected(self):
        names=[x['name'] for x in m.expected_ports()]
        with self.assertRaisesRegex(RuntimeError,'order'):m.read_s8p(text_network(),list(reversed(names)))
        with self.assertRaisesRegex(RuntimeError,'200'):m.read_s8p('\n'.join(text_network().splitlines()[:-1]),names)
        with self.assertRaisesRegex(RuntimeError,'Nonfinite'):m.read_s8p(text_network().replace('0.8 0','nan 0',1),names)

    def test_current_source_and_all_physical_port_guards(self):
        config,record,imported=valid_records();self.assertEqual(len(m.validate_inputs(config,record,imported)),8)
        bad=copy.deepcopy(imported);bad['input_odb_sha256']='0'*64
        with self.assertRaisesRegex(RuntimeError,'provenance'):m.validate_inputs(config,record,bad)
        bad=copy.deepcopy(record);bad['ports'][3]['negative']['pin']='7'
        with self.assertRaisesRegex(RuntimeError,'physical'):m.validate_inputs(config,bad,imported)
        bad=copy.deepcopy(config);bad['native_solve_completion_observed']=False
        with self.assertRaisesRegex(RuntimeError,'completion'):m.validate_inputs(bad,record,imported)

    def test_native_structured_deactivation_schema_and_inventory_are_preserved(self):
        config,record,imported=valid_records();self.assertEqual(len(m.validate_inputs(config,record,imported)),8)
        bad=copy.deepcopy(record);bad['disabled_passives']=[x['display_entry'] for x in bad['disabled_passives']]
        with self.assertRaisesRegex(RuntimeError,'structured'):m.validate_inputs(config,bad,imported)
        bad=copy.deepcopy(record);bad['disabled_passives'][0]['return_codes']['res']=3
        with self.assertRaisesRegex(RuntimeError,'unambiguously'):m.validate_inputs(config,bad,imported)
        bad=copy.deepcopy(imported);bad['source_snapshot']['active_circuit_elements']['RLC'][0]='Other R999'
        with self.assertRaisesRegex(RuntimeError,'inventory'):m.validate_inputs(config,record,bad)

    def test_export_success_requires_documented_integer_zero(self):
        m.require_export_success(0)
        for bad in [True,False,0.0,1,2,None]:
            with self.assertRaisesRegex(RuntimeError,'export failed'):m.require_export_success(bad)

    def test_actual_Ansys_IronPython2_loads_portable_reader(self):
        ipy=pathlib.Path('C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/commonfiles/IronPython/ipy64.exe')
        if not ipy.is_file():self.skipTest('Ansys IronPython unavailable')
        source=str(pathlib.Path(m.__file__).resolve());code='from System import Int16;p='+repr(source)+';n={};exec(compile(open(p,"rb").read(),p,"exec"),n);assert len(n["expected_ports"]())==8;n["require_export_success"](Int16(0));print("IP2_INT16_PASS")'
        result=subprocess.run([str(ipy),'-c',code],check=True,capture_output=True,text=True);self.assertIn('IP2_INT16_PASS',result.stdout)

if __name__=='__main__':unittest.main()
