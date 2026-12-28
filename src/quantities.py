"""Preliminary quantities and resource budgets. All physical inputs are explicit."""
from decimal import Decimal as D, ROUND_CEILING, ROUND_HALF_UP
import math,datetime,re
from pathlib import Path

def number(x,zero=False):
    if isinstance(x,bool) or not isinstance(x,(int,float,D)) or not math.isfinite(x) or abs(x)>1e10 or x<0 or (not zero and x==0):
        raise ValueError('Нужно '+('неотрицательное' if zero else 'положительное')+' число до 10¹⁰')
    return D(str(x))
def txt(s,n=100):
    if not isinstance(s,str) or not s.strip() or len(s)>n or any(ord(c)<32 for c in s):raise ValueError('Некорректная подпись')
    return s.strip()
def count(v):
    x=number(v)
    if x!=int(x) or x>1000000:raise ValueError('Требуется целое количество')
    return x
def fields(row,allowed):
    unknown=set(row)-set(allowed.split())
    if unknown:raise ValueError('Лишние поля: '+', '.join(sorted(unknown)))
def money(v):return v.quantize(D('0.01'),rounding=ROUND_HALF_UP)
def ceil(v):return v.to_integral_value(rounding=ROUND_CEILING)
def item(r):
    kind=r['kind']
    common='kind name waste_pct price source ref '
    n=lambda k:number(r[k])
    note=''
    area=volume=None
    copies=count(r.get('count',1))
    if kind in ('brick','block','insulation','concrete') and 'net_m3' not in r:
        fields(r,common+'count length_m height_m openings '+dict(brick='thickness_m pieces_per_m3',block='thickness_m block_m3',insulation='layers pack_m2',concrete='thickness_m')[kind])
        L,H=n('length_m'),n('height_m')
        holes=D(0)
        if len(r.get('openings',[]))>500:raise ValueError('До 500 проёмов')
        for o in r.get('openings',[]):
            fields(o,'width_m height_m count')
            w,h=number(o['width_m']),number(o['height_m'])
            if w>L or h>H:raise ValueError('Проём больше грани')
            holes+=w*h*count(o.get('count',1))
        area=(L*H-holes)*copies
        if area<=0:raise ValueError('Проверьте площадь проёмов')
        note=f'({L} × {H} − {holes}) × {copies} = {area} м²'
        if kind!='insulation':volume=area*n('thickness_m')
    if kind in ('brick','block','concrete'):
        if 'net_m3' in r:
            fields(r,common+'net_m3 '+dict(brick='pieces_per_m3',block='block_m3',concrete='')[kind])
            volume=n('net_m3')
        note+=f' · {volume} м³'
        if kind=='brick':
            qty,unit=volume*n('pieces_per_m3'),'шт'
            note+=f" × {n('pieces_per_m3')} шт/м³ по раскладке"
        elif kind=='block':
            qty,unit=volume/n('block_m3'),'шт'
            note+=f" / {n('block_m3')} м³ без учёта швов"
        else:qty,unit=volume,'м³'
    elif kind=='insulation':
        qty=area*count(r['layers'])
        unit='м²'
        note+=f" × {r['layers']} сл."
        if 'pack_m2' in r:
            qty/=n('pack_m2')
            unit='уп'
            note+=f" / {n('pack_m2')} м²/уп"
    elif kind=='rebar':
        fields(r,common+'length_m count kg_per_m')
        qty,unit=n('length_m')*copies*n('kg_per_m'),'кг'
        note=f"{n('length_m')} м × {copies} × {n('kg_per_m')} кг/м по спецификации"
    elif kind=='resource':
        fields(r,common+'qty unit')
        qty,unit=n('qty'),txt(r['unit'],12)
        note='По ведомости заказчика'
    else:raise ValueError('Нет такого материала')
    waste=number(r.get('waste_pct',0),True)
    if waste>100:raise ValueError('Запас от 0 до 100 %')
    order=qty*(1+waste/100)
    order=ceil(order) if unit in ('шт','шт.','уп','уп.') else order.quantize(D('.001'),rounding=ROUND_CEILING)
    if order>1e10:raise ValueError('Слишком большое количество')
    price=money(number(r['price'],True)) if r.get('price') is not None else None
    if price is not None and price!=number(r['price'],True):raise ValueError('Цена с точностью до копейки')
    cost=money(order*price) if price is not None else None
    if cost is not None and cost>1e12:raise ValueError('Разбейте смету на части')
    return dict(name=txt(r['name']),ref=txt(r.get('ref','—')),unit=unit,quantity=float(qty),waste_pct=float(waste),order=float(order),price=None if price is None else float(price),cost=None if cost is None else float(cost),source=txt(r.get('source','Не указан'),200),basis=note.lstrip(' ·'),area_m2=float(area) if area else None,volume_m3=float(volume) if volume else None)
def budget(items):
    if not 1<=len(items)<=500:raise ValueError('Нужно 1–500 позиций')
    rows=[]
    for i,r in enumerate(items,1):
        try:rows.append(item(r))
        except (ValueError,TypeError,KeyError,AttributeError) as e:raise ValueError(f'Позиция {i}: {e}') from e
    missing=[i for i,r in enumerate(rows,1) if r['price'] is None]
    subtotal=sum((D(str(r['cost'])) for r in rows if r['cost'] is not None),D(0))
    if subtotal>1e12:raise ValueError('Разбейте смету на части')
    return dict(rows=rows,missing_prices=missing,priced_rub=float(subtotal),total_rub=None if missing else float(subtotal),notice='Предварительная закупка. Запас и округление по строкам. Без автоматического добавления НДС, работ, доставки и индексов. Не нормативная смета.')
def _save_cached(wb,path,rows):
    # Only for this fixed workbook. Keep formulas live and cache initial decimal results.
    import io,zipfile,xml.etree.ElementTree as ET
    values={f'H{i}':r['cost'] if r['cost'] is not None else 'Нет цены' for i,r in enumerate(rows,5)}
    total=sum((D(str(r['cost'])) for r in rows if r['cost'] is not None),D(0))
    values[f'H{5+len(rows)}']='Нет всех цен' if any(r['cost'] is None for r in rows) else total
    data=io.BytesIO()
    wb.calculation.fullCalcOnLoad=True
    wb.calculation.calcMode='auto'
    wb.save(data)
    ns='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
    with zipfile.ZipFile(data) as zin,zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as zout:
        for name in zin.namelist():
            buf=zin.read(name)
            if name=='xl/worksheets/sheet1.xml':
                tree=ET.fromstring(buf)
                for c in tree.iter(ns+'c'):
                    if c.find(ns+'f') is None:continue
                    v=values.pop(c.attrib['r'])
                    c.set('t','str' if isinstance(v,str) else 'n')
                    node=c.find(ns+'v')
                    if node is None:node=ET.SubElement(c,ns+'v')
                    node.text=str(v)
                if values:raise ValueError('Не найдены формулы сметы')
                buf=ET.tostring(tree,encoding='utf-8')
            zout.writestr(name,buf)

def workbook(data,path,project,region,as_of):
    from openpyxl import Workbook,load_workbook
    from openpyxl.styles import Font,PatternFill,Alignment
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation
    from openpyxl.formatting.rule import FormulaRule
    date=datetime.date.fromisoformat(as_of)
    wb=Workbook()
    w=wb.active;w.title='Закупка'
    b=wb.create_sheet('Объёмы')
    def string(c,s):
        c.value=s
        c.data_type='s'
    def banner(sh,row,s,color):
        sh.merge_cells(start_row=row,end_row=row,start_column=1,end_column=9)
        c=sh.cell(row,1);string(c,s);c.font=Font(name='Calibri',size=14 if row==1 else 11,color='FFFFFF',bold=row==1)
        c.fill=PatternFill('solid',fgColor=color);c.alignment=Alignment(vertical='center',indent=1,wrap_text=True);sh.row_dimensions[row].height=34
    rows=data['rows'];last=4+len(rows)
    for sh,titles,widths in [(w,['№','Ресурс','Ед.','Потребность','Запас, %','Заказать','Цена, ₽','Сумма, ₽','Источник'],[6,32,9,16,13,16,16,19,32]),(b,['№','Ресурс','Код / объект','Площадь, м²','Объём, м³','Ед.','Потребность','Запас, %','Основание'],[6,28,18,16,16,9,16,13,55])]:
        banner(sh,1,sh.title.upper()+'   /   '+txt(project),'18334B')
        banner(sh,2,txt(region)+'   •   '+date.strftime('%d.%m.%Y')+'   •   '+data['notice'],'245865')
        banner(sh,3,'Голубые ячейки — ввод цены в рублях. Пустая цена блокирует итог. При изменении объёмов пересоберите файл.' if sh==w else 'Проверьте вычеты, единицы и исходную спецификацию. По строкам возможны разные материалы одной конструкции.','425971')
        for j,t in enumerate(titles,1):
            c=sh.cell(4,j,t);c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='126C74')
            sh.column_dimensions[get_column_letter(j)].width=widths[j-1]
        sh.row_dimensions[4].height=24
        sh.freeze_panes='C5';sh.auto_filter.ref=f'A4:I{last}';sh.sheet_view.showGridLines=False
        sh.print_title_rows='1:4';sh.page_setup.orientation='landscape';sh.page_setup.fitToWidth=1;sh.page_setup.fitToHeight=0;sh.sheet_properties.pageSetUpPr.fitToPage=True
    for i,r in enumerate(rows,5):
        for sh,values in [(w,[i-4,r['name'],r['unit'],r['quantity'],r['waste_pct'],r['order'],r['price'],None,r['source']]),(b,[i-4,r['name'],r['ref'],r['area_m2'],r['volume_m3'],r['unit'],r['quantity'],r['waste_pct'],r['basis']])]:
            sh.row_dimensions[i].height=55
            for j,v in enumerate(values,1):
                c=sh.cell(i,j)
                if isinstance(v,str):string(c,v)
                else:c.value=v
                c.alignment=Alignment(wrap_text=True,vertical='center')
                c.fill=PatternFill('solid',fgColor='EDF4F7' if i%2 else 'FAFCFD')
                if j>3 and j<9:c.number_format='#,##0.000'
        w[f'G{i}'].fill=PatternFill('solid',fgColor='D7EDFF')
        w[f'H{i}']=f'=IF(AND(ISNUMBER(G{i}),G{i}>=0),ROUND(F{i}*G{i},2),"Нет цены")'
        for col in 'GH':w[f'{col}{i}'].number_format='#,##0.00'
    val=DataValidation(type='decimal',operator='greaterThanOrEqual',formula1='0',allow_blank=True,showErrorMessage=True)
    w.add_data_validation(val);val.add(f'G5:G{last}')
    w.conditional_formatting.add(f'H5:H{last}',FormulaRule(formula=['ISTEXT(H5)'],fill=PatternFill('solid',fgColor='FFE0B6')))
    w[f'B{last+1}']='Итого по всем строкам, ₽'
    w[f'H{last+1}']=f'=IF(COUNT(H5:H{last})={len(rows)},SUM(H5:H{last}),"Нет всех цен")'
    w[f'H{last+1}'].number_format='#,##0.00'
    for c in w[last+1]:c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='18334B')
    _save_cached(wb,path,rows)
    check=load_workbook(path,read_only=True)
    try:
        if len(check.sheetnames)!=2 or check.active.max_row!=last+1:raise ValueError('Некорректная книга')
    finally:check.close()
    with_values=load_workbook(path,data_only=True,read_only=True)
    try:
        actual=[r[0] for r in with_values.active.iter_rows(min_col=8,max_col=8,min_row=5,values_only=True)]
        expected=[r['cost'] if r['cost'] is not None else 'Нет цены' for r in rows]
        expected.append(data['total_rub'] if data['total_rub'] is not None else 'Нет всех цен')
        if actual!=expected:raise ValueError('Суммы XLSX не совпали с расчётом')
    finally:with_values.close()
