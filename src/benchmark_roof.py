"""Local timings for file operations only, no running CAD required."""
from pathlib import Path
import tempfile,os,statistics,time
import ezdxf,roof

def measure(name,fn,n):
    samples=[]
    for i in range(n):
        start=time.perf_counter()
        data=fn()
        samples.append(1000*(time.perf_counter()-start))
    print(name,n,'median ms',round(statistics.median(samples),2),'max',round(max(samples),2),flush=True)
    return data

with tempfile.TemporaryDirectory() as folder:
    os.environ['ALLOWED_PATHS']=folder
    d=ezdxf.new('R2010',units=4)
    for i in range(1000):d.modelspace().add_line((i,0,0),(i,2000,300))
    d.saveas(Path(folder)/'a.dxf')
    measure('registry',roof.installed,8)
    info=measure('prepare1000',lambda:roof.prepare('a.dxf',{'0':'S'},'mm','sapr'),5)
    assert info['count']==1000
    measure('resume',lambda:roof.context(info['id']),20)
    measure('list',roof.context,10)
