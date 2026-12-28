using System;
using System.IO;
using System.Linq;
using System.Web.Script.Serialization;
using Autodesk.Revit.UI;
using Autodesk.Revit.UI.Events;
using Autodesk.Revit.DB;
namespace Manager6 {
 public sealed class Reader:IExternalApplication {
  static readonly string Folder=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"AutoCAD MCP Manager 6","revit");
  DateTime next;
  public Result OnStartup(UIControlledApplication a){a.Idling+=Poll;return Result.Succeeded;}
  public Result OnShutdown(UIControlledApplication a){a.Idling-=Poll;return Result.Succeeded;}
  void Poll(object sender,IdlingEventArgs args){
   if(DateTime.UtcNow<next)return;
   next=DateTime.UtcNow.AddMilliseconds(350);
   try{
    if(!Directory.Exists(Folder))return;
    foreach(var f in Directory.EnumerateFiles(Folder,"*.req").Take(4)){
     Guid id;if(!Guid.TryParseExact(Path.GetFileNameWithoutExtension(f),"N",out id)||DateTime.UtcNow.Subtract(File.GetLastWriteTimeUtc(f)).TotalSeconds>5)continue;
     var req=File.ReadAllText(f).Split(' ');
     var active=((UIApplication)sender).ActiveUIDocument;
     object result=new{ok=false};
     if(active!=null){
      var doc=active.Document;
      if(req[0]=="status")result=new{ok=true,project=doc.Title};
      else{
       var c=new FilteredElementCollector(doc);
       switch(req[0]){
        case "families":c.OfClass(typeof(Family));break;
        case "schedules":c.OfClass(typeof(ViewSchedule));break;
        case "elements":c.WhereElementIsNotElementType();break;
        default:continue;
       }
       result=new{ok=true,project=doc.Title,items=c.Cast<Element>().Skip(int.Parse(req[1])).Take(100).Select(e=>new{id=e.UniqueId,name=e.Name,category=e.Category==null?"":e.Category.Name}).ToArray()};
      }
     }
     var tmp=Path.ChangeExtension(f,".answer");
     File.WriteAllText(tmp,new JavaScriptSerializer().Serialize(result));
     File.Move(tmp,Path.ChangeExtension(f,".out"));
     File.Delete(f);
    }
   }catch(Exception e){System.Diagnostics.Trace.WriteLine(e.Message);}
  }
 }
}