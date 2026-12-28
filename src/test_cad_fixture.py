"""Optional independent CAD reference, CadQuery 2.6.1. No user geometry."""
from pathlib import Path
import math,sys
import cadquery as cq
out=Path(sys.argv[1])
out.mkdir(parents=True,exist_ok=True)
# Hollow circular section with an orthogonal support in its own local frame.
pipe=cq.Workplane('XY').circle(500).circle(350).extrude(2500)
support=cq.Workplane('XY').box(1200,1200,100).translate((0,0,-50))
assy=cq.Assembly()
assy.add(support,name='base')
assy.add(pipe,name='pipe')
assy.constrain('base','Fixed')
assy.constrain('base@faces@>Z','pipe@faces@<Z','Plane')
assy.solve()
assert abs(pipe.val().Volume()-math.pi*(500**2-350**2)*2500)<.01
shape=assy.toCompound()
assert shape.isValid() and len(shape.Solids())==2
assert abs(shape.BoundingBox().zlen-2600)<.1
cq.exporters.export(shape,str(out/'assembly.step'))
again=cq.importers.importStep(str(out/'assembly.step'))
assert abs(again.val().Volume()-shape.Volume())<1
cq.exporters.export(pipe,str(out/'pipe.stl'),tolerance=.1,angularTolerance=.05)
print('STEP and STL PASS',shape.BoundingBox().zlen,flush=True)
