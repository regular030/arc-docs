"""Current2119 custody/flag guards with synthetic fixtures, not SI results."""
import hashlib
import json
import pathlib
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import review_mdi_2119_results as m
from test_review_mdi_0620_results import fixture

class Reader2119Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=pathlib.Path(self.temp.name)/'runs'/'z85f2da399a17e';self.root.mkdir(parents=True)
        self.source=self.root.parent/'n89a94ee637c7b'/'p.siw';self.source.parent.mkdir()
        self.source.write_bytes(b'new2119 pristine fixture')
        self.project=self.root/'p.siw';self.project.write_bytes(b'new2119 solved fixture')
        source_sha=hashlib.sha256(self.source.read_bytes()).hexdigest()
        self.record={'status':'PRISTINE_2119_IMPORT_VERIFIED_NO_SOLVE','source_sha256':source_sha,
          'input_odb_sha256':m.RAW_SHA256,'cad_sha256':m.CAD_SHA256,
          'actual_import_archive_sha256':m.COMPAT_SHA256,'project':str(self.source)}
        self.record_path=self.source.parent/'dec8-import-readiness.json'
        self.record_path.write_text(json.dumps(self.record));self.record_sha=hashlib.sha256(self.record_path.read_bytes()).hexdigest()
        self.prep={'source_native_sha256':source_sha,'source_raw_odb_sha256':m.RAW_SHA256,
          'source_compat_odb_sha256':m.COMPAT_SHA256,'derivative_project':str(self.project),
          'source_native_preserved':True,'source_compat_preserved':True,'full_original_RLC_count':199,
          'fresh_import_readiness_sha256':self.record_sha,
          'source_snapshot':{'disjoint_flags':dict((n,False) for n in m.MDI_NAMES)}}
        self.prep_path=self.root/'mdi-dec8-preparation.json';self.prep_path.write_text(json.dumps(self.prep))
        csv,native,html=fixture();self.flags=self.source.parent/'d8l2119z-flags.csv';self.flags.write_text(csv)
        raw=self.root/'p.siwaveresults'/'0000_d8l2119z';raw.mkdir(parents=True)
        for name,text in [('ImpedanceHotSpotz.txt',native),('ImpedanceHotSpot.html',html),
          ('0000_d8l2119z.cfg','config'),('SegmentsZ.txt','raw'),('Segments.txt','raw'),
          ('Traces.txt','raw'),('StatisticsTraces.txt','raw')]: (raw/name).write_text(text)
        self.output=self.root/'review2119.json'
        self.config={'project_file':str(self.project),'source_file':str(self.source),
          'project_sha256':hashlib.sha256(self.project.read_bytes()).hexdigest(),
          'preparation_sha256':hashlib.sha256(self.prep_path.read_bytes()).hexdigest(),
          'csv_file':str(self.flags),'output_json':str(self.output)}
        for patcher in (patch.object(m,'SOURCE_SHA256',source_sha),
          patch.object(m,'IMPORT_READINESS_SHA256',self.record_sha),
          patch.dict(m.REVIEWED,{'SOURCE_SHA':source_sha,'IMPORT_READINESS_SHA256':self.record_sha})):
            patcher.start();self.addCleanup(patcher.stop)

    def test_fresh_context_reads_only_and_names_old_anchor_historical(self):
        result=m.review(self.config)
        self.assertEqual(result['simulation'],'d8l2119z')
        self.assertEqual(result['input_raw_odb_sha256'],m.RAW_SHA256)
        self.assertEqual(result['import_readiness_sha256'],self.record_sha)
        self.assertEqual(result['csv']['flagged_leg_records'],2)
        self.assertIn('historical_0620_TX_anchor_matches_in_new_flagged_records',result)
        self.assertNotIn('source_mapped_internal_TX_positive_leg_current_matches',result)
        self.assertFalse(result['complete_normal_and_flagged_profile']);self.assertFalse(result['board_pass'])
        self.assertFalse(result['solver_called']);self.assertEqual(self.source.read_bytes(),b'new2119 pristine fixture')
        with self.assertRaises(ValueError):m.review(self.config)

    def test_old_readiness_or_disjoint_prep_stops_before_output(self):
        original=self.record_path.read_bytes();self.record_path.write_bytes(b'old0620 record')
        with self.assertRaisesRegex(ValueError,'import-readiness hash'):m.review(self.config)
        self.assertFalse(self.output.exists());self.record_path.write_bytes(original)
        self.prep['source_snapshot']['disjoint_flags']['KETH_TX_P']=True
        self.prep_path.write_text(json.dumps(self.prep));self.config['preparation_sha256']=hashlib.sha256(self.prep_path.read_bytes()).hexdigest()
        with self.assertRaisesRegex(ValueError,'topology flags'):m.review(self.config)
        self.assertFalse(self.output.exists())

    def test_old_project_or_csv_path_is_not_silently_reused(self):
        self.config['project_file']=str(self.root.parent/'z8c2709cdc9aa5'/'p.siw')
        with self.assertRaisesRegex(ValueError,'native paths'):m.review(self.config)
        self.assertFalse(self.output.exists());self.config['project_file']=str(self.project)
        self.config['csv_file']=str(self.source.parent/'d8g0620z-flags.csv')
        with self.assertRaisesRegex(ValueError,'flagged CSV'):m.review(self.config)
        self.assertFalse(self.output.exists())

    def test_compact_flag_rows_preserve_all_values_order_and_slices(self):
        result=m.review(self.config)
        packet=m.compact_report(result)
        self.assertTrue(packet['all_flagged_rows_included'])
        self.assertEqual(packet['total_flagged_rows'],len(result['csv']['records']))
        self.assertEqual(len(packet['rows']),2)
        for packed,original in zip(packet['rows'],result['csv']['records']):
            row=dict(zip(packet['columns'],packed))
            for key in ('csv_row','net','layer','type','impedance_ohm','segment_length_mm','deviation_percent'):
                self.assertEqual(row[key],original[key])
            self.assertEqual([row['start_x_mm'],row['start_y_mm']],original['start_mm'])
            self.assertEqual([row['end_x_mm'],row['end_y_mm']],original['end_mm'])
        self.assertEqual(m.compact_report(result,0,1)['rows']+m.compact_report(result,1,1)['rows'],packet['rows'])
        self.assertFalse(m.compact_report(result,1,1)['all_flagged_rows_included'])
        self.assertEqual(packet['native_html_summary_tables_as_exported'],result['native_html_tables'])
        self.assertEqual(len(packet['all_mdi_legs']),8)
        self.assertEqual(next(r for r in packet['all_mdi_legs'] if r[0]=='ETH_RX_P'),['ETH_RX_P',0,None,None])
        with self.assertRaises(ValueError):m.compact_report(result,-1)
        with self.assertRaises(ValueError):m.compact_report(result,3)
        changed=dict(result);changed['simulation']='d8i1654z'
        with self.assertRaisesRegex(ValueError,'actual2119'):m.compact_report(changed)

    def test_actual_ironpython2_loads_exact_frozen_chain(self):
        ipy=pathlib.Path('C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/commonfiles/IronPython/ipy64.exe')
        if not ipy.exists():self.skipTest('Actual Ansys IronPython unavailable')
        path=str(pathlib.Path(m.__file__).resolve())
        result=subprocess.run([str(ipy),'-c','p='+repr(path)+";n={};exec(compile(open(p,'rb').read(),p,'exec'),n);print('PASS')"],capture_output=True,text=True,check=True)
        self.assertIn('PASS',result.stdout)

if __name__=='__main__':unittest.main()
