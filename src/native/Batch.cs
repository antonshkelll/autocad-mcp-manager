// Adapted for AutoCAD 2021 from debug23win/autocad-mcp (Apache-2.0).
// SpdsDrafting, NativeTables, DrawingVerification. See licenses/debug23win.
using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
namespace CadMcp {
public partial class Native {
 static object Batch(Database db,Request q){
 using(var tx=db.TransactionManager.StartTransaction()){
 bool sheet=q.op=="sheet";
 if(!sheet&&!db.TileMode)throw new ArgumentException("Откройте Модель");
 var space=(BlockTableRecord)tx.GetObject(db.CurrentSpaceId,OpenMode.ForRead);
 if(sheet){
 var layouts=(DBDictionary)tx.GetObject(db.LayoutDictionaryId,OpenMode.ForRead);
 var layout=(Layout)tx.GetObject(layouts.GetAt(q.layout),OpenMode.ForRead);
 if(layout.ModelType)throw new ArgumentException("Нужен лист");
 space=(BlockTableRecord)tx.GetObject(layout.BlockTableRecordId,OpenMode.ForRead);
 }
 var entities=new List<Entity>();
 Action<Entity> add=e=>{tx.GetObject(space.ObjectId,OpenMode.ForWrite);space.AppendEntity(e);tx.AddNewlyCreatedDBObject(e,true);entities.Add(e);};
 if(q.op=="verify"||q.op=="collision"){
 foreach(string h in q.profiles)entities.Add(Read(db,tx,h));
 if(q.op=="collision"){
 var hits=new List<string[]>();
 for(int i=0;i<entities.Count;i++)for(int j=0;j<i;j++){
 var a=(Solid3d)entities[i];var b=(Solid3d)entities[j];
 if(a.CheckInterference(b))hits.Add(new[]{a.Handle.ToString(),b.Handle.ToString()});
 }
 return new{ok=true,pairs=hits,checked_count=entities.Count};}
 }else if(sheet){
 var sizes=new Dictionary<string,double[]>{{"A0",new double[]{1189,841}},{"A1",new double[]{841,594}},{"A2",new double[]{594,420}},{"A3",new double[]{420,297}},{"A4",new double[]{210,297}}};
 double w=sizes[q.format][0],h=sizes[q.format][1],ox=w-190,oy=5;
 Action<double,double,double,double,bool> line=(x,y,u,v,t)=>add(new Line(new Point3d(x,y,0),new Point3d(u,v,0)){LineWeight=t?LineWeight.LineWeight050:LineWeight.LineWeight025});
 line(20,5,w-5,5,true);line(20,5,20,h-5,true);line(20,h-5,w-5,h-5,true);line(w-5,h-5,w-5,5,true);
 Action<double,double,double,double,bool> TLine=(x,y,u,v,t)=>line(ox+x,oy+y,ox+u,oy+v,t);
         TLine(0,0,185,0,true);TLine(185,0,185,55,true);TLine(185,55,0,55,true);TLine(0,55,0,0,true);
        for(int y=5;y<55;y+=5)TLine(0,y,65,y,false);
        foreach(int x in new[]{10,20,30,40,55,65})TLine(x,30,x,55,x==65);
        foreach(int x in new[]{20,40,55,65})TLine(x,0,x,30,x==65);
        TLine(65,45,185,45,false);TLine(65,30,185,30,false);TLine(65,15,185,15,false);TLine(135,0,135,30,false);TLine(135,25,185,25,false);
        TLine(150,15,150,30,false);TLine(165,15,165,30,false);
        TLine(65,55,65,65,false);TLine(65,65,185,65,false);TLine(185,65,185,55,false);
 Action<double,double,string,double> Text=(x,y,v,height)=>add(new DBText{Position=new Point3d(ox+x,oy+y,0),Height=height,TextString=v});
 Text(136,26.5,"Стадия",2);Text(151,26.5,"Лист",2);Text(166,26.5,"Листов",2);
 Text(67,19,q.title,2.5);
 if(q.cells.Length>0){
 var table=new Table();table.TableStyle=db.Tablestyle;table.Position=new Point3d(25,h-10,0);
 int rows=q.cells.Length,columns=q.cells[0].Length;
 table.SetSize(rows,columns);table.SetRowHeight(10);table.SetColumnWidth(35);
 if(columns>1&&table.Cells[0,0].IsMerged==true)table.UnmergeCells(CellRange.Create(table,0,0,0,columns-1));
 for(int i=0;i<rows;i++)for(int j=0;j<columns;j++)table.Cells[i,j].TextString=q.cells[i][j];
 table.GenerateLayout();add(table);table.RecomputeTableBlock(true);}
 }else if(q.op=="parts"){
 foreach(var b in q.boxes){
 var s=new Solid3d();s.CreateBox(Size(b[3]),Size(b[4]),Size(b[5]));
 s.TransformBy(Matrix3d.Rotation(b[6],Vector3d.ZAxis,Point3d.Origin));
 s.TransformBy(Matrix3d.Displacement(new Vector3d(b[0],b[1],b[2])));add(s);}
 }else{
 var sections=q.sections.Select(b=>new Circle(new Point3d(b[0],b[1],b[2]),Vector3d.ZAxis,Size(b[3]))).ToArray();
 if(q.op=="profile")add(sections[0]);
 else try{var s=new Solid3d();s.SetDatabaseDefaults(db);s.CreateLoftedSolid(sections.Cast<Entity>().ToArray(),new Entity[0],null,new LoftOptions());add(s);}
 finally{foreach(var c in sections)c.Dispose();}
 }
 var bounds=entities[0].GeometricExtents;
 var details=new List<object>();
 foreach(var e in entities){
 var box=e.GeometricExtents;bounds.AddExtents(box);
 double volume=e is Solid3d?((Solid3d)e).MassProperties.Volume:0;
 if(e is Solid3d&&!(volume>0))throw new ArgumentException("Пустое тело");
 details.Add(new{kind=e.GetType().Name,min=Pt(box.MinPoint),max=Pt(box.MaxPoint),volume=volume});}
 var size=Pt(bounds.MaxPoint).Zip(Pt(bounds.MinPoint),(a,b)=>a-b).ToArray();
 bool pass=q.expected==null||(q.expected.Length==3&&size.Zip(q.expected,(x,y)=>Math.Abs(x-y)<=q.tolerance).All(x=>x));
 bool write=q.apply&&pass&&q.op!="verify";
 var ids=write?entities.Select(e=>e.Handle.ToString()).ToArray():new string[0];
 if(write)tx.Commit();
 return new{ok=true,committed=write,handles=ids,actual_size=size,expected=q.expected,passed=pass,geometry=details,visual_review_required=true};
 }}
}}

