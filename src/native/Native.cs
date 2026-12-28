using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Web.Script.Serialization;
using Autodesk.AutoCAD.ApplicationServices;
using Application=Autodesk.AutoCAD.ApplicationServices.Core.Application;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.EditorInput;
using Autodesk.AutoCAD.Runtime;
using Br=Autodesk.AutoCAD.BoundaryRepresentation;
namespace CadMcp {
public sealed class Request {
 public string doc,op,source;
 public string[] profiles;
 public long edge,face,expires;
 public double a,b;
 public double[][] boxes,sections;
 public double[] expected;
 public double tolerance;
 public bool apply;
 public string format,title,layout;
 public string[][] cells;
}
public partial class Native {
 static long Id(SubentityId s){return s.IndexPtr.ToInt64();}
 static double[] Pt(Point3d p){return new[]{p.X,p.Y,p.Z};}
 static double Size(double x){if(!(x>0 && x<1e9))throw new ArgumentException("Invalid distance");return x;}
 static Entity Read(Database db,Transaction tx,string h){
 ObjectId id=db.GetObjectId(false,new Handle(Convert.ToInt64(h,16)),0);
 var e=tx.GetObject(id,OpenMode.ForRead) as Entity;
 if(e==null||e.OwnerId!=db.CurrentSpaceId)throw new ArgumentException("Use entities in active model space");
 return e;}
 static object Edges(Solid3d s,Request q,out SubentityId edge,out SubentityId face){
 edge=default(SubentityId);face=default(SubentityId);
 var rows=new List<object>();bool match=false;
 using(var br=new Br.Brep(new FullSubentityPath(new[]{s.ObjectId},new SubentityId(SubentityType.Null,IntPtr.Zero)))){
 foreach(Br.Face f in br.Faces){
 var fid=f.SubentityPath.SubentId;
 foreach(Br.BoundaryLoop l in f.Loops)foreach(Br.Edge e in l.Edges){
 var eid=e.SubentityPath.SubentId;
 if(rows.Count>=4000)throw new ArgumentException("Too many edges");
 rows.Add(new {edge=Id(eid),face=Id(fid),start=Pt(e.Vertex1.Point),end=Pt(e.Vertex2.Point)});
 if(Id(eid)==q.edge && (q.op=="fillet"||Id(fid)==q.face)){match=true;edge=eid;face=fid;}
 }}}
 if(q.op!="edges"&&!match)throw new ArgumentException("Refresh solid_edges; edge or adjacent face missing");
 return new{ok=true,edges=rows};}
 static object ProjectMesh(Database db,Transaction tx,Request q){
 if(q.profiles==null||q.profiles.Length==0||q.profiles.Length>128||q.profiles.Distinct(StringComparer.OrdinalIgnoreCase).Count()!=q.profiles.Length)
    throw new ArgumentException("Expected 1-128 distinct solid handles");
 if(!String.IsNullOrEmpty(q.title)&&!String.Equals(Path.GetFileName(db.Filename),q.title,StringComparison.OrdinalIgnoreCase))throw new ArgumentException("Active DWG changed");
 var objects=new List<object>();int count=0;
 foreach(string h in q.profiles){
    var solid=Read(db,tx,h) as Solid3d;
    if(solid==null)throw new ArgumentException("Not a solid: "+h);
    var bounds=solid.GeometricExtents;
    var opt=new MeshFaceterData();
    opt.FaceterMeshType=2;
    opt.FaceterDevSurface=bounds.MinPoint.DistanceTo(bounds.MaxPoint)*0.0001;
    opt.FaceterDevNormal=Math.PI/36;
    var mesh=SubDMesh.GetObjectMesh(solid,opt);
    var vertices=mesh.VertexArray;var faces=mesh.FaceArray;
    var triangles=new List<double[][]>();
    for(int i=0;i<faces.Count;){
      int n=faces[i++];
      if(n<3||n>4||i+n>faces.Count)throw new ArgumentException("Invalid mesh face");
      for(int j=1;j<n-1;j++){
        if(++count>60000)throw new ArgumentException("Select fewer solids (60000 triangles max)");
        triangles.Add(new[]{Pt(vertices[faces[i]]),Pt(vertices[faces[i+j]]),Pt(vertices[faces[i+j+1]])});
      }
      i+=n;
    }
    objects.Add(new{handle=h,volume=solid.MassProperties.Volume,triangles=triangles});
 }
 return new{ok=true,unit=(int)db.Insunits,objects=objects};
 }
 public static object Apply(Database db,Request q){
 if(new[]{"viewport","slice","level","section"}.Contains(q.op))return Extra(db,q);
 if(q.op=="sheet"||q.op=="parts"||q.op=="profile"||q.op=="loft_auto"||q.op=="verify"||q.op=="collision")return Batch(db,q);
 if(!db.TileMode)throw new ArgumentException("Activate Model tab");
 using(var tx=db.TransactionManager.StartTransaction()){
 if(q.op=="mesh")return ProjectMesh(db,tx,q);
 var dst=(BlockTableRecord)tx.GetObject(db.CurrentSpaceId,OpenMode.ForRead);
 Solid3d s;
 if(q.op=="loft"||q.op=="sweep"){
 if(q.profiles==null||q.profiles.Length<2||q.profiles.Length>64||q.profiles.Distinct(StringComparer.OrdinalIgnoreCase).Count()!=q.profiles.Length)throw new ArgumentException("Use 2-64 distinct handles");
 var sections=q.profiles.Select(h=>Read(db,tx,h)).ToArray();
 if(q.op=="sweep"&&(sections.Length!=2||!(sections[1] is Curve)))throw new ArgumentException("Expected profile and path");
 foreach(var e in sections.Take(q.op=="loft"?sections.Length:1))
 if(!(e is Region)&&(!(e is Curve)||!((Curve)e).Closed||!e.IsPlanar))throw new ArgumentException("Profile must be closed and planar");
 s=new Solid3d();
 try{
 s.SetDatabaseDefaults(db);
 if(q.op=="loft")s.CreateLoftedSolid(sections,new Entity[0],null,new LoftOptions());
 else {var opt=new SweepOptionsBuilder();opt.Align=SweepOptionsAlignOption.AlignSweepEntityToPath;opt.BasePoint=((Curve)sections[1]).StartPoint;
 s.CreateSweptSolid(sections[0],sections[1],opt.ToSweepOptions());}
 tx.GetObject(dst.ObjectId,OpenMode.ForWrite);dst.AppendEntity(s);tx.AddNewlyCreatedDBObject(s,true);
 }catch{if(s.ObjectId.IsNull)s.Dispose();throw;}
 }else{
 s=Read(db,tx,q.source) as Solid3d;
 if(s==null)throw new ArgumentException("Expected 3DSOLID");
 SubentityId edge,face;var list=Edges(s,q,out edge,out face);
 if(q.op=="edges")return list;
 tx.GetObject(s.ObjectId,OpenMode.ForWrite);
 if(q.op=="fillet")s.FilletEdges(new[]{edge},new DoubleCollection(new[]{Size(q.a)}),new DoubleCollection(new[]{0.0}),new DoubleCollection(new[]{0.0}));
 else if(q.op=="chamfer")s.ChamferEdges(new[]{edge},face,Size(q.a),Size(q.b));
 else throw new ArgumentException("Unsupported operation");
 }
 double volume=s.MassProperties.Volume;
 if(!(volume>0))throw new ArgumentException("Empty result");
 var result=new{ok=true,handle=s.Handle.ToString(),volume=volume};
 tx.Commit();return result;
 }}
 [CommandMethod("ACMCP6RUN",CommandFlags.Modal)]
 public static void Execute(){
 var d=Application.DocumentManager.MdiActiveDocument;
 var token=d.Editor.GetString(" Job ID: ");
 Guid id;if(token.Status!=PromptStatus.OK||!Guid.TryParseExact(token.StringResult,"N",out id))return;
 ProcessJob(d,id);}
 static void ProcessJob(Document d,Guid id){
 string path=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"AutoCAD MCP Manager 6","jobs",id.ToString("N"));
 var json=new JavaScriptSerializer{MaxJsonLength=24000000};object result;
 try{
 if(!File.Exists(path+".json"))return;
 File.Move(path+".json",path+".active");
 var q=json.Deserialize<Request>(File.ReadAllText(path+".active"));
 if(q.expires<DateTimeOffset.UtcNow.ToUnixTimeSeconds()||!String.Equals(d.Name,q.doc,StringComparison.OrdinalIgnoreCase))throw new ArgumentException("Document changed or request expired");
 if(q.op=="screen"){using(var image=d.CapturePreviewImage(800,600))using(var stream=new MemoryStream()){image.Save(stream,System.Drawing.Imaging.ImageFormat.Png);result=new{ok=true,png=Convert.ToBase64String(stream.ToArray())};}}else result=Apply(d.Database,q);
 }catch(System.Exception ex){result=new{ok=false,error=ex.Message};}
 try{File.WriteAllText(path+".tmp",json.Serialize(result));File.Move(path+".tmp",path+".out");}catch(System.Exception ex){d.Editor.WriteMessage(ex.Message);}
 }
}}



