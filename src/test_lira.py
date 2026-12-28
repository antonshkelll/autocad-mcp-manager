import tempfile,unittest,os,sys
from pathlib import Path
from unittest.mock import patch,Mock
import lira_bridge as l

sys.path.insert(0,str(Path(__file__).with_name('lira_tools.zip')))
from lira_sapr_mcp.adapters.results import ResultsReader

class Lira(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name)
        env=patch.dict(os.environ,ALLOWED_PATHS=d.name)
        env.start()
        self.addCleanup(env.stop)
        self.ctx=dict(target='sapr',members=[dict(id='M1',xyz_mm=[[0,0,0],[1000,0,0]]),dict(id='M2',xyz_mm=[[1000,0,0],[0,0,2000]])])

    def test_nodes(self):
        for unit,end in enumerate((2,200,2000)):
            nodes,bars,m=l.tables(self.ctx,unit)
            self.assertEqual(len(nodes),3)
            self.assertEqual(nodes[-1][-1],end)
            self.assertEqual(bars[-1],[2,10,'2, 3'])
        with self.assertRaises(ValueError):l.tables(self.ctx,4)

    def test_build(self):
        app=Mock()
        app.MeasurementUnits.Geometry=0
        doc=app.CreateNewDocument.return_value
        doc.PathName=str(self.root/'draft_test.lir')
        doc.SaveAs.side_effect=lambda p,_:Path(p).write_bytes(b'test')
        t=Mock()
        with patch.object(l,'table_for',return_value=t):
            t.Apply.return_value=(False,'error')
            with self.assertRaises(ValueError):l.build(app,self.ctx,'test')
            doc.SaveAs.assert_not_called()
            t.Apply.return_value=(True,'')
            self.assertEqual(l.build(app,self.ctx,'test')['bars'],2)
            app.StartAnalysis.assert_not_called()

    def test_fep(self):
        src=self.root/'Расчёт.fep'
        src.write_bytes(b'fixture')
        with patch.object(l,'lira10_paths',return_value=[Path('lira.exe')]),patch.object(l.subprocess,'Popen') as run:
            l.calculate(src.name,'id')
            self.assertEqual(run.call_args.args[0],['lira.exe',str(self.root/'calc_id.fep'),'CALCULATION'])
            self.assertEqual(src.read_bytes(),b'fixture')

    def test_solver(self):
        (self.root/'x.lir').write_bytes(b'fixture')
        with patch.object(l,'sapr') as app:
            app.return_value.StartAnalysis.return_value=False
            with self.assertRaises(ValueError):l.calculate('x.lir','a')
            app.return_value.StartAnalysis.return_value=True
            self.assertEqual(l.calculate('x.lir','b')['file'],'calc_b.lir')
            for name in ['../x.lir','draft_x.lir','calc_b.lir','x.exe']:
                with self.assertRaises(ValueError):l.calculate(name,'c')

    def test_read(self):
        reader=Mock(spec=ResultsReader)
        reader.main_data.return_value=dict(nodes=3,elements=2)
        reader.node_displacements.return_value=[dict(node=1,case=1,Z=0.1)]
        reader.element_forces.return_value=[dict(element=1,case=1,N=3)]
        for kind in ('nodes','forces'):
            self.assertEqual(l.result_rows(reader,'demo',kind,[1],1)['total'],1)
            for ids in ([1,2],[4]):
                with self.assertRaises(ValueError):l.result_rows(reader,'demo',kind,ids,1)
        reader.node_displacements.return_value=[dict(node=1,case=1,Z=float('nan'))]
        with self.assertRaises(ValueError):l.result_rows(reader,'demo','nodes',[1],1)
if __name__=='__main__':unittest.main()
