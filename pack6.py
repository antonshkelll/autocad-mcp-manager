from pathlib import Path
import zipfile,hashlib,subprocess,sys
pins={'ifcopenshell':'0.9.0.post1 290acc68c564b5393785deb67818191481181eda8c409c141fd37081fb3361f0','isodate':'0.7.2 28009937d8031054830160fce6d409ed342816b543597cece116d966c6d99e15','lark':'1.3.1 c629b661023a014c37da873b4ff58a817398d12635d3bbb2c5a03be7fe5d1e12','shapely':'2.1.2 743044b4cfb34f9a67205cee9279feaf60ba7d02e69febc2afc609047cb49179'}
def patch(s):
 a=s.index('            leader.TextString = str(text)',s.index('leader = _msp().AddMLeader'))
 b=s.index('            info = _entity_info(leader)',a)
 s=s[:a]+'''            if isinstance(leader,(tuple,list)):
                leader=next(v for v in leader if hasattr(v,'TextString'))
            try:
'''+''.join('    '+line for line in s[a:b].splitlines(True))+'''                if str(leader.TextString)!=str(text):raise ValueError("MLeader text mismatch")
            except Exception:
                leader.Delete()
                raise
'''+s[b:]
 a=s.index('        def _sync():',s.index('    async def linetype_load'))
 b=s.index('            existing =',a)
 return s[:a]+'''        def _sync(safe_name=safe_name):
            doc = _acad_doc()
            if safe_name.upper()=='CENTER' and safe_file is None:
                from pathlib import Path
                import os
                fn=_default_lin_file(doc)
                for f in (Path(os.environ['APPDATA'])/'Autodesk'/'AutoCAD 2021'/'R24.0'/'rus'/'Support').glob(Path(fn).name):
                    if '*осевая,' in f.read_bytes().decode('cp1251','ignore').lower():
                        safe_name='осевая'
'''+s[b:]
with zipfile.ZipFile('payload6.zip','w',8) as out,zipfile.ZipFile('payload.zip') as src:
 for n in src.namelist():
    data=src.read(n)
    if n=='pro/backends/com_backend.py':
        data=patch(data.decode()).encode()
        compile(data,n,'exec')
    out.writestr(n,data)
 for name,pin in pins.items():
    ver,h=pin.split()
    folder=Path('../skillwheels')
    if not list(folder.glob(name+'-'+ver+'-*.whl')):
        subprocess.check_call([sys.executable,'-m','pip','download','--only-binary=:all:','--no-deps','--python-version','312','--platform','win_amd64','-d',str(folder),name+'=='+ver])
    f=next(folder.glob(name+'-'+ver+'-*.whl'))
    if hashlib.sha256(f.read_bytes()).hexdigest()!=h:raise ValueError(name)
    with zipfile.ZipFile(f) as z:
        for n in z.namelist():
            if not n.endswith('/'):out.writestr('ifc/'+n,z.read(n))
