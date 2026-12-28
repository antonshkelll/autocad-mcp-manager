using System;
using System.IO;
using System.Linq;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.Runtime;
using System.Web.Script.Serialization;
namespace CadMcp {
public class Tests{
 [CommandMethod("MCP5VERIFY")]
 public void Verify(){
 var log=Path.Combine(Path.GetDirectoryName(typeof(Tests).Assembly.Location),"test.log");
 File.WriteAllText(log,"start\n");
 try{using(var db=new Database(true,true)){
 string[] h;
 using(var t=db.TransactionManager.StartTransaction()){
 var m=(BlockTableRecord)t.GetObject(db.CurrentSpaceId,OpenMode.ForWrite);
 var box=new Solid3d();box.CreateBox(200,200,100);
 var box2=new Solid3d();box2.CreateBox(200,200,100);
 Entity[] a={new Circle(Point3d.Origin,Vector3d.ZAxis,10),new Circle(new Point3d(0,0,50),Vector3d.ZAxis,20),new Line(Point3d.Origin,new Point3d(0,0,50)),box,box2};
 foreach(var e in a){m.AppendEntity(e);t.AddNewlyCreatedDBObject(e,true);}
 h=a.Select(x=>x.Handle.ToString()).ToArray();t.Commit();}
 var j=new JavaScriptSerializer{MaxJsonLength=24000000};
 using(var t=db.TransactionManager.StartTransaction()){
  var m=(BlockTableRecord)t.GetObject(db.CurrentSpaceId,OpenMode.ForWrite);
  var cylinder=new Solid3d();cylinder.CreateFrustum(3000,1000,1000,1000);
  m.AppendEntity(cylinder);t.AddNewlyCreatedDBObject(cylinder,true);
  var slope=new Solid3d();slope.CreateWedge(4000,3000,2000);
  m.AppendEntity(slope);t.AddNewlyCreatedDBObject(slope,true);
  h=h.Concat(new[]{cylinder.Handle.ToString(),slope.Handle.ToString()}).ToArray();
  t.Commit();
 }
 try{
 var result=Native.Apply(db,new Request{op="mesh",profiles=new[]{h[3],h[5],h[6]}});
 File.WriteAllText(log+".mesh",j.Serialize(result));
 }catch(System.Exception ex){File.AppendAllText(log,"mesh "+ex+"\n");}
 string paper=null;
 using(var tx=db.TransactionManager.StartTransaction()){
 foreach(DBDictionaryEntry ent in (DBDictionary)tx.GetObject(db.LayoutDictionaryId,OpenMode.ForRead))
 if(!((Layout)tx.GetObject(ent.Value,OpenMode.ForRead)).ModelType){paper=ent.Key;break;}
 }
 foreach(var item in new[]{
 new Request{op="profile",sections=new[]{new double[]{0,0,50,12}}},
 new Request{op="loft_auto",sections=new[]{new double[]{0,0,0,10},new double[]{0,0,50,20}},expected=new double[]{40,40,50},tolerance=.01},
 new Request{op="parts",boxes=new[]{new double[]{0,0,0,20,30,40,0}},apply=true,expected=new double[]{10,20,30}},
 new Request{op="collision",profiles=new[]{h[3],h[4]}},
 new Request{op="verify",profiles=new[]{h[3]},expected=new double[]{200,200,100}},
 new Request{op="sheet",layout=paper,format="A3",title="Test",cells=new[]{new[]{"A","B"},new[]{"1","2"}}}
 }){
 try{File.AppendAllText(log,item.op+" "+j.Serialize(Native.Apply(db,item))+"\n");}
 catch(System.Exception ex){File.AppendAllText(log,item.op+" "+ex+"\n");}}
 foreach(string op in new[]{"loft","sweep","fillet","chamfer"}){
 try{
 var q=new Request{op=op,profiles=new[]{h[0],h[op=="loft"?1:2]},a=5,b=5,source=h[op=="fillet"?3:4]};
 if(op=="fillet"||op=="chamfer"){
 dynamic data=Native.Apply(db,new Request{op="edges",source=q.source});
 q.edge=data.edges[0].edge;q.face=data.edges[0].face;
 }
 File.AppendAllText(log,op+" "+j.Serialize(Native.Apply(db,q))+"\n");
 }catch(System.Exception ex){File.AppendAllText(log,op+" "+ex+"\n");}}
 }}catch(System.Exception ex){File.AppendAllText(log,ex.ToString());}
 }}}
