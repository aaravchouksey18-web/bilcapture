import csv
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('capture', ROOT/'host/capture.py')
capture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(capture)

def valid():
    return dict(schema=capture.SCHEMA,synthetic=True,seq=1,status='OK',fresh=True,
                shutdown_verified=True,atime=246,gain=1,elapsed_ms=93,c=100,r=101,g=102,b=103)
class CaptureTests(unittest.TestCase):
    def test_good_csv(self):
        output=io.StringIO();self.assertEqual(capture.convert(['# SYNTHETIC\n',json.dumps(valid())], output,True),1)
        self.assertEqual(list(csv.DictReader(io.StringIO(output.getvalue())))[0]['c'],'100')
    def test_invalid_fields(self):
        changes=[('seq',0),('seq',True),('atime',246.0),('gain',True),('c',-1),('c',True),('c',65536),('fresh',False),('shutdown_verified',False),('elapsed_ms',1),('status','DIAGNOSIS'),('synthetic',False),('schema','other')]
        for key,value in changes:
            with self.subTest(key=key,value=value):
                row=valid();row[key]=value
                with self.assertRaises(ValueError):capture.validate(row,0,True)
    def test_fault_row(self):
        r=valid();r.update(status='BUS_ERROR',fresh=False,c=None,r=None,g=None,b=None)
        capture.validate(r,0,True)
        r['c']=100
        with self.assertRaises(ValueError):capture.validate(r,0,True)
    def test_saturation(self):
        r=valid();r['c']=10240
        with self.assertRaises(ValueError):capture.validate(r,0,True)
        r['status']='SATURATED';capture.validate(r,0,True)
    def test_duplicate_and_empty(self):
        with self.assertRaises(ValueError):capture.validate(valid(),1,True)
        with self.assertRaises(ValueError):capture.convert([],io.StringIO(),True)
    def test_cli_success_and_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/'synthetic.csv'
            cmd=[sys.executable,str(ROOT/'host/capture.py'),'--source','synthetic','--output',str(out)]
            r=subprocess.run(cmd,input=json.dumps(valid())+'\n',text=True,capture_output=True)
            self.assertEqual(r.returncode,0,r.stderr);before=out.read_bytes()
            r=subprocess.run(cmd,input=json.dumps(valid())+'\n',text=True,capture_output=True)
            self.assertEqual(r.returncode,2);self.assertEqual(out.read_bytes(),before)
    def test_cli_invalid_and_missing(self):
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/'bad.csv';cmd=[sys.executable,str(ROOT/'host/capture.py'),'--source','synthetic','--output',str(out)]
            r=subprocess.run(cmd,input='garbage\n',text=True,capture_output=True)
            self.assertEqual(r.returncode,2);self.assertFalse(out.exists());self.assertTrue(Path(str(out)+'.partial').exists())
            r=subprocess.run(cmd+['--input',str(Path(td)/'missing')],text=True,capture_output=True)
            self.assertEqual(r.returncode,2);self.assertNotIn('Traceback',r.stderr)
    def test_fault_stream(self):
        executable = Path(sys.argv[0]).resolve().parent/'unused'
        # Real algorithm -> formatter -> validator is driven by run_offline.sh separately.
        r=valid();r.update(status='SHUTDOWN_FAILED',fresh=False,shutdown_verified=False,c=None,r=None,g=None,b=None)
        capture.validate(r,0,True)
        r['shutdown_verified']=True
        with self.assertRaises(ValueError):capture.validate(r,0,True)
if __name__=='__main__':unittest.main()
