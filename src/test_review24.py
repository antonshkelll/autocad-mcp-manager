import os,tempfile,unittest
from unittest.mock import patch
from pathlib import Path
import review24 as r
from test_nano24 import ITEMS
class Safety(unittest.TestCase):
    def test_preview(self):
        for item in ITEMS:
            self.assertIn('#',r.geometry([item])['XY']['view'])
        key=r.issue(ITEMS)
        r.confirm(key,ITEMS,True)
        with self.assertRaises(ValueError):r.confirm(key,ITEMS,True)
        with self.assertRaises(ValueError):r.confirm(r.issue(ITEMS),ITEMS[:-1],True)
        with self.assertRaises(ValueError):r.confirm(r.issue(ITEMS),ITEMS,False)
        with patch.object(r.time,'monotonic',return_value=0):key=r.issue(ITEMS)
        with patch.object(r.time,'monotonic',return_value=601):
            with self.assertRaises(ValueError):r.confirm(key,ITEMS,True)
    def test_diff(self):
        def row(i,h):return dict(source=i,xyz_mm=[[0,0,0],[1,1,h]],section=str(h),layer='A')
        a=dict(source='test.dxf',members=[row('A',1),row('B',1)])
        b=dict(source='test.dxf',members=[row('A',2),row('C',1)])
        changes=r.changes(a,b)
        for k,v in [('section','A'),('xyz_mm','A'),('added','C'),('removed','B')]:
            self.assertEqual(changes[k]['handles'],[v])
        with self.assertRaises(ValueError):r.changes(a,dict(b,source='other.dxf'))
    def test_changed(self):
        import office_ru
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,ALLOWED_PATHS=d):
            path=Path(d)/'a.lir'
            path.write_bytes(b'old')
            key=r.review(filename=path.name)['review_id']
            path.write_bytes(b'new')
            with self.assertRaises(ValueError):r.confirm(key,r.calculation(path.name),True)
            f=Path(d)/'a.dwg'
            f.write_bytes(b'before')
            snap=office_ru.save_snapshot(f,'test')
            f.write_bytes(b'after')
            out=office_ru.restore(snap['id'])
            self.assertEqual((Path(d)/out['file']).read_bytes(),b'before')
            self.assertEqual(f.read_bytes(),b'after')
if __name__=='__main__':unittest.main()
