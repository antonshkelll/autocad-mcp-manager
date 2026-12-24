using System;
using System.IO;
using System.Linq;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.Runtime;
using System.Web.Script.Serialization;
namespace CadMcp {
public class Tests{
 [CommandMethod("MCP4VERIFY")]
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
 var j=new JavaScriptSerializer();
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
