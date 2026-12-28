using System;
using System.IO;
using System.Linq;
using System.Threading;
using System.IO.Pipes;
using System.Security.Principal;
using System.Collections.Concurrent;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Application=Autodesk.AutoCAD.ApplicationServices.Core.Application;
namespace CadMcp {
public partial class Native:Autodesk.AutoCAD.Runtime.IExtensionApplication {
 static readonly ConcurrentQueue<Guid> pending=new ConcurrentQueue<Guid>();
 static volatile bool done;
 static NamedPipeServerStream listener;
 public void Initialize(){
  Application.Idle+=Idle;
  new Thread(Listen){IsBackground=true}.Start();
 }
 public void Terminate(){done=true;Application.Idle-=Idle;if(listener!=null)listener.Dispose();}
 static void Listen(){
  var acl=new PipeSecurity();
  acl.SetAccessRuleProtection(true,false);
  acl.AddAccessRule(new PipeAccessRule(WindowsIdentity.GetCurrent().User,PipeAccessRights.FullControl,System.Security.AccessControl.AccessControlType.Allow));
  while(!done)try{
   using(var p=new NamedPipeServerStream("CadMcp6-"+System.Diagnostics.Process.GetCurrentProcess().Id,PipeDirection.InOut,1,PipeTransmissionMode.Byte,PipeOptions.Asynchronous,128,128,acl)){
    listener=p;p.WaitForConnection();
    byte[] data=new byte[32];int n=0;
    while(n<32){
     var ar=p.BeginRead(data,n,32-n,null,null);
     if(!ar.AsyncWaitHandle.WaitOne(1500))break;
     int got=p.EndRead(ar);if(got==0)break;n+=got;
    }
    Guid id;
    if(n==32&&pending.Count<8&&Guid.TryParseExact(System.Text.Encoding.ASCII.GetString(data),"N",out id))pending.Enqueue(id);
   }
  }catch(System.Exception){Thread.Sleep(500);}
 }
 static void Idle(object sender,EventArgs args){
  Guid id;if(pending.IsEmpty)return;
  try{
   var d=Application.DocumentManager.MdiActiveDocument;
   if(d==null||!d.Editor.IsQuiescent||!pending.TryDequeue(out id))return;
   using(d.LockDocument()){ProcessJob(d,id);}
  }catch(System.Exception ex){System.Diagnostics.Trace.WriteLine(ex.Message);}
 }
 static object Extra(Database db,Request q){
  using(var tx=db.TransactionManager.StartTransaction()){
   var space=(BlockTableRecord)tx.GetObject(db.CurrentSpaceId,OpenMode.ForRead);
   var ids=new System.Collections.Generic.List<string>();
   Action<Entity> add=e=>{if(!space.IsWriteEnabled)space.UpgradeOpen();space.AppendEntity(e);tx.AddNewlyCreatedDBObject(e,true);ids.Add(e.Handle.ToString());};
   var a=q.expected;
   Point3d pt=new Point3d(a[0],a[1],a[2]);
   if(q.op=="viewport"){
    if(db.TileMode)throw new ArgumentException("Activate layout");
    var v=Read(db,tx,q.source) as Viewport;
    if(v==null||v.Number==1)throw new ArgumentException("Select a floating viewport");
    v.UpgradeOpen();bool locked=v.Locked;v.Locked=false;
    v.ViewDirection=new Vector3d(a[3],a[4],a[5]).GetNormal();
    v.ViewTarget=pt;v.ViewCenter=Point2d.Origin;v.ViewHeight=Size(q.a);
    if(!String.IsNullOrEmpty(q.format)){
      var styles=(DBDictionary)tx.GetObject(db.VisualStyleDictionaryId,OpenMode.ForRead);
      if(!styles.Contains(q.format))throw new ArgumentException("Visual style unavailable");
      v.VisualStyleId=styles.GetAt(q.format);
    }
    v.Locked=locked;ids.Add(v.Handle.ToString());
   }else if(q.op=="slice"){
    var orig=Read(db,tx,q.source) as Solid3d;
    if(orig==null||!db.TileMode)throw new ArgumentException("Select model solid");
    using(var copy=(Solid3d)orig.Clone())
    using(var plane=new Plane(pt,new Vector3d(a[3],a[4],a[5]).GetNormal())){
     double vol=copy.MassProperties.Volume;
     using(var other=copy.Slice(plane,true)){
      if(other==null||copy.MassProperties.Volume>=vol)throw new ArgumentException("Plane did not split solid");
      copy.TransformBy(Matrix3d.Displacement(new Vector3d(a[6],a[7],a[8])));add(copy);
     }
    }
   }else{
    double h=Size(q.a);
    Action<double,double,double,double> line=(x,y,u,v)=>add(new Line(pt+new Vector3d(x,y,0),pt+new Vector3d(u,v,0)));
    Action<double,double> label=(x,y)=>add(new DBText{Position=pt+new Vector3d(x,y,0),TextString=q.title,Height=h});
    if(q.op=="level"){line(-h,h,0,0);line(0,0,h,h);line(0,0,0,2*h);line(0,2*h,8*h,2*h);label(h,2.4*h);}
    else foreach(double x in new[]{0.0,Size(q.b)}){
     line(x-h,0,x+h,0);line(x,-3*h,x,0);line(x,0,x-h*.35,-h);line(x,0,x+h*.35,-h);label(x+h,-2*h);
    }
   }
   if(q.apply)tx.Commit();
   return new{ok=true,committed=q.apply,count=ids.Count,handles=q.apply?ids.ToArray():new string[0]};
  }
 }
}}
