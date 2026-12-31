"""Regression cases for V6. Run from an isolated runtime, never the active project."""
import tempfile,unittest,os,json,math,struct
from pathlib import Path
from unittest.mock import patch
from openpyxl import load_workbook
import quantities as q,drawing_ru as cad
from skills_host import route
cases=[
 ('Посчитай стоимость стен и сделай ведомость в Excel',{'budget'}),
 ('Проверь дубли линий, затем проставь размеры и штриховку',{'review','drafting'}),
 ('Сделай юго-западную изометрию на листе А3',{'sheet'}),
 ('Построй тело по трём поперечным сечениям и скругли кромки',{'cad3d'}),
 ('Вытяни профиль вдоль кривой и проверь пересечения',{'cad3d','review'}),
 ('Из файла дом.ifc сделай вид спереди, сбоку и сверху',{'ifc','views'}),
 ('Покажи перечень семейств в Ревите и визуализацию в Блендере',{'revit','blender'}),
 ('Создай копию чертежа перед правками и затем проверь размеры',{'history','review'}),
 ('Дай чертёж фланца с болтовой окружностью',{'flange'}),
 ('Сформируй план этажа, разрез и фасады по ГОСТ',{'plan','views','review'}),
 ('Сохрани параметры нашего бюро и выведи комплект блоков',{'library'}),
 ('Сколько газобетона купить с запасом?',{'budget'})]
class Checks(unittest.TestCase):
 def setUp(self):
    tmp=tempfile.TemporaryDirectory()
    self.addCleanup(tmp.cleanup)
    self.folder=Path(tmp.name)
    env=patch.dict(os.environ,ALLOWED_PATHS=tmp.name)
    env.start();self.addCleanup(env.stop)
 def test_ru(self):
    for text,expected in cases:
        with self.subTest(text=text):
            self.assertLessEqual(expected,{r['id'] for r in route(text)['matches']})
    self.assertNotIn('blender',{r['id'] for r in route('Стоимость материалов на дом')['matches']})
    self.assertIn('Режим без записи',route('Только проверь, ничего не меняй')['next'])
 def test_lira_words(self):
    for text in ('Как смоделировать крышу в AutoCAD?', 'Проверь полировку детали','Изолировать слой'):
        self.assertFalse({'roof','handoff'} & {r['id'] for r in route(text)['matches']})
    for text in ('в ЛИРЕ-САПР','для Лиры','LIRA','ЛИРОЙ'):
        self.assertTrue({'roof','handoff'} <= {r['id'] for r in route(text)['matches']})
 def test_read_only_language(self):
    for phrase in ('ничего не изменять','без внесения изменений','не меняйте','только для чтения','не сохранять','без правок'):
        result=route('Из AutoCAD в nanoCAD и ЛИРА-САПР, '+phrase)
        self.assertIn('Режим без записи',result['next'],phrase)
        self.assertNotIn('handoff',[r['id'] for r in result['matches']])
    self.assertNotIn('ifc_create',str(route('Покажи IFC без записи')))
 def test_excel(self):
    for price,expected in [(None,'Нет всех цен'),(0,0),(12.35,6.18)]:
        data=q.budget([dict(kind='resource',name='Сталь',unit='кг',qty=.5,price=price)])
        path=self.folder/'book.xlsx'
        q.workbook(data,path,'Тест','Пример','2026-12-28')
        self.assertEqual(load_workbook(path,data_only=True).active['H6'].value,expected)
        self.assertEqual(load_workbook(path).active['H5'].data_type,'f')
 def test_curved(self):
    ring=[(math.cos(i*math.pi/12),math.sin(i*math.pi/12),0) for i in range(24)]
    faces=[]
    for i,a in enumerate(ring):
        b=ring[(i+1)%24];c=(*a[:2],3);d=(*b[:2],3)
        faces.extend([(a,b,c),(c,b,d),((0,0,0),b,a),((0,0,3),c,d)])
    raw={'objects':[dict(handle='AF',triangles=faces,volume=36*math.sin(math.pi/12))],'unit':6}
    mesh=cad.native_mesh(raw,['AF'])
    self.assertEqual(len(mesh),96)
    out=cad.views([], '', ['AF'],0,{},native=raw)
    self.assertEqual(out['contours'],[1,1,1,1])
    self.assertEqual(out['open_fragments'],0)
    with self.assertRaises(ValueError):cad.native_mesh(raw,['B'])
    faces.pop()
    with self.assertRaises(ValueError):cad.native_mesh(raw,['AF'])
 def test_stl(self):
    faces=list(cad.triangles([[0,0,0,3,4,5]]))
    p=self.folder/'box.stl'
    p.write_bytes(bytes(80)+struct.pack('<I',12)+b''.join(struct.pack('<12fH',0,0,0,*sum(t,()),0) for t in faces))
    self.assertEqual(cad.views([],p.name,[],2,{},stl_unit='m')['contours'],[1,1,1,1])
    with self.assertRaises(ValueError):cad.views([],p.name,[],2,{})
    p.write_bytes(p.read_bytes()[:-3])
    with self.assertRaises(ValueError):cad.views([],p.name,[],2,{},stl_unit='m')
if __name__=='__main__':unittest.main()
