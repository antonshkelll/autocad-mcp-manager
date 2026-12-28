import tempfile,unittest,os,json
from unittest.mock import patch,Mock
from pathlib import Path
from types import SimpleNamespace as NS
import ezdxf,roof

class Exchange(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name)
        env=patch.dict(os.environ,ALLOWED_PATHS=d.name)
        env.start()
        self.addCleanup(env.stop)
        self.source=self.root/'Пример.dwg'
        self.source.write_bytes(b'AC1027-test')
        self.src=NS(ActiveDocument=NS(Saved=True,FullName=str(self.source)))
        self.dst=Mock()
        self.dst.Documents.Open.side_effect=lambda path:setattr(self.dst,'ActiveDocument',NS(FullName=path,Saved=True))

    def test_roundtrip(self):
        for a,b in [('nano','autocad'),('autocad','nano')]:
            with patch('win32com.client.GetActiveObject',side_effect=[self.src,self.dst,self.dst]):
                data=roof.cad_session(a,b,self.source.name,'Проверить оси','')
                self.assertEqual((self.root/data['file']).read_bytes(),self.source.read_bytes())
                self.assertFalse(roof.cad_session('','','','',data['id'])['changed'])
                self.assertIn(data['id'],roof.transfer()['recent'])

    def test_dirty_and_wrong(self):
        for flag,name in [(False,self.source.name),(True,'Другая.dwg')]:
            self.src.ActiveDocument.Saved=flag
            with self.assertRaises(ValueError):roof.handoff(self.src,self.dst,name,{})
        self.dst.Documents.Open.assert_not_called()

    def test_active_mismatch(self):
        self.dst.Documents.Open.side_effect=None
        self.dst.ActiveDocument=self.src.ActiveDocument
        with self.assertRaises(ValueError):roof.handoff(self.src,self.dst,self.source.name,{})

    def test_detection(self):
        for k in roof.TARGETS:
            with patch.object(roof,'installed',return_value=[k]),patch.object(roof,'nano',return_value={'via':'COM'}):
                s=roof.status(True)
                self.assertIn(roof.TARGETS[k],s['lira'])
                self.assertIn('Готов',s['nano'])
        with patch.object(roof,'installed',return_value=['sapr','lira10']):
            with self.assertRaises(ValueError):roof.prepare('a.dxf',{'0':'S'},'mm')

    def test_nano_http(self):
        with patch('http.client.HTTPConnection') as conn:
            r=conn.return_value.getresponse.return_value
            r.status=200
            r.read.side_effect=[b'{"status":"ok"}',b'{"name":"a.dwg","entities_count":2}']
            self.assertEqual(roof.nano_http()['entities_count'],2)

    def test_invalid_axes(self):
        d=ezdxf.new(units=4)
        p=self.root/'a.dxf'
        def reject(unit):
            d.saveas(p)
            with self.assertRaises(ValueError):roof.prepare(p.name,{'0':'S'},unit,'sapr')
        d.modelspace().add_line((0,0),(1,1))
        reject('m')
        d.modelspace().add_line((1,1),(0,0))
        reject('mm')
        with self.assertRaises(ValueError):roof.checked('../a.dxf','.dxf')

    def test_snapshot(self):
        with patch.object(roof,'nano',return_value={'lines':[[[0,0,0],[1,1,1]]]}):
            data=roof.prepare('',{'Верх':'S1'},'cm','sapfir','крыша.dwg')
        self.assertEqual(data['members'][0]['xyz_mm'][1],[10,10,10])
        p=self.root/'a.csv'
        for value in ['nan','inf','-2']:
            p.write_text(';'.join(roof.HEADER)+'\n'+data['id']+';M1;1;case;0;'+value)
            with self.assertRaises(ValueError):roof.overlay(data['id'],p.name)
        (self.root/data['axes']).write_bytes(b'changed')
        with self.assertRaises(ValueError):roof.context(data['id'])

if __name__=='__main__':unittest.main()
