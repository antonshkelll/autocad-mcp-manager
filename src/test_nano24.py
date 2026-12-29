import asyncio
import unittest
from unittest.mock import Mock,patch
import nano24 as n

A=[0,0,0]
B=[100,0,0]
ITEMS=[
    dict(kind='line',start=A,end=B),
    dict(kind='circle',center=A,radius=2),
    dict(kind='polyline',points=[[0,0],[1,0],[1,1]],closed=True),
    dict(kind='text',point=A,value='Ось 1',height=2),
    dict(kind='dimension',start=A,end=B,point=[50,10,0]),
    dict(kind='box',center=A,size=[10,20,30]),
    dict(kind='cylinder',center=A,radius=5,height=20),
]

class NanoTests(unittest.TestCase):
    def setUp(self):
        self.doc=Mock(FullName='C:/test.dwg',Name='test.dwg',Path='C:/',Saved=True,ReadOnly=False)
        self.doc.ModelSpace.Count=0
        self.doc.GetVariable.return_value=4
        self.doc.Layers.Item.return_value=Mock(Name='Оси',Lock=False,LayerOn=True,Freeze=False)
        self.token=n.identity(self.doc)

    def test_check_axes(self):
        report=n.axes([('a',A,B),('b',B,A),('c',A,A),('d',[100.01,0,0],[200,0,0])],.1)
        self.assertEqual(report['duplicates'],['b'])
        self.assertEqual(report['short'],['c'])
        self.assertEqual(len(report['possible_gaps']),1)

    def test_validation(self):
        self.assertEqual(n.validate(ITEMS)['total'],7)
        for items in ([],ITEMS*15,[dict(ITEMS[0],end=A)],[dict(ITEMS[1],radius=float('nan'))],
                      [dict(ITEMS[2],closed=1)],[dict(ITEMS[3],value='%<unsafe>')],
                      [dict(ITEMS[4],point=[1,2])],[dict(ITEMS[5],size=[1,2,0])],
                      [dict(ITEMS[6],height=-1)],[dict(kind='SendCommand')]):
            with self.assertRaises(ValueError):n.validate(items)

    def test_inspect(self):
        info=n.inspect(self.doc,'entities',0)
        self.assertEqual(info['document_id'],self.token)
        self.assertEqual(info['insunits'],4)
        self.doc.FullName='D:/test.dwg'
        with self.assertRaises(ValueError):n.draw(self.doc,self.token,'Оси',ITEMS)

    def test_draw(self):
        with patch.object(n,'vector',side_effect=lambda x:list(x)):
            result=n.draw(self.doc,self.token,'Оси',ITEMS)
        self.assertEqual(len(result['handles']),7)
        self.assertFalse(result['saved'])
        self.doc.Save.assert_not_called()
        self.doc.ModelSpace.AddDimAligned.assert_called_once()

    def test_rollback(self):
        with patch.object(n,'add',side_effect=[Mock(),RuntimeError()]) as add:
            first=Mock()
            add.side_effect=[first,RuntimeError()]
            with self.assertRaises(ValueError):n.draw(self.doc,self.token,'Оси',ITEMS)
            first.Delete.assert_called_once()
        self.doc.Layers.Item.return_value.Lock=True
        with self.assertRaises(ValueError):n.draw(self.doc,self.token,'Оси',ITEMS)

    def test_permissions(self):
        funcs={}
        def tool(title,write=False):
            return lambda fn:funcs.setdefault(fn.__name__,fn)
        n.register(tool,False)
        self.assertEqual(set(funcs),set(n.READ))
        n.register(tool,True)
        self.assertEqual(set(funcs),set(n.READ+n.WRITE))
        with self.assertRaises(ValueError):asyncio.run(funcs['nano_draw'](self.token,'Оси',ITEMS))

if __name__=='__main__':unittest.main()
