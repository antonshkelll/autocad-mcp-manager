using System;
using System.IO;
using System.Text;
using System.Net;
using System.Diagnostics;
using System.Reflection;
using System.Security.Cryptography;
using System.Threading;
using System.IO.Compression;
using System.Windows;
using System.Windows.Controls;

partial class Manager {
 const string asset="AutoCAD-MCP-Manager-V6.exe", feed="https://github.com/antonshkelll/autocad-mcp-manager/releases/";
 static string self=Assembly.GetExecutingAssembly().Location;
 static string build=Assembly.GetExecutingAssembly().GetName().Version.ToString(3);
 static string store {get{return home+@"\versions";}}
 static string state {get{return store+@"\active.txt";}}
 static string Slot(string v){
 if(!System.Text.RegularExpressions.Regex.IsMatch(v,@"\A6\.0\.[1-9][0-9]{0,3}\z"))throw new InvalidDataException("Неверная версия");
 Safe(store);var dir=store+"\\"+v;Safe(dir);return dir;
 }
 static string ProgramPath(string v){return Slot(v)+"\\"+asset;}
 static string Runtime(string v,string origin){return (v==origin?home:Slot(v))+@"\runtime";}
 static void Atomic(string dest,string content){
 Safe(dest);var tmp=dest+"."+Guid.NewGuid();
 File.WriteAllText(tmp,content,new UTF8Encoding(false));
 try{if(File.Exists(dest))File.Replace(tmp,dest,null);else File.Move(tmp,dest);}
 finally{if(File.Exists(tmp))File.Delete(tmp);}
 }
 // Active, previous, bootstrap, highest attempted, automatic checks.
 static string[] State(){
 Safe(state);if(!File.Exists(state))return null;
 var a=File.ReadAllText(state).Split('|');
 if(a.Length!=5||(a[4]!="on"&&a[4]!="off"))throw new InvalidDataException("Проверьте настройки обновления");
 for(int i=0;i<4;i++)Slot(a[i]);
 return a;
 }
 static void Record(string msg){
 try{File.AppendAllText(home+@"\updates.log",DateTime.Now.ToString("s")+" "+msg+Environment.NewLine,Encoding.UTF8);}catch{}
 }
 static void Bootstrap(){
 Safe(store);Directory.CreateDirectory(store);
 if(State()!=null)return;
 Directory.CreateDirectory(Slot(build));
 string p=ProgramPath(build);Safe(p);
 if(!File.Exists(p)||Digest(File.OpenRead(p))!=Digest(File.OpenRead(self))){
 string temp=p+"."+Guid.NewGuid();File.Copy(self,temp);
 if(File.Exists(p))File.Replace(temp,p,null);else File.Move(temp,p);}
 Atomic(state,String.Join("|",build,build,build,build,"on"));
 }
 static string Key(){using(var r=new StreamReader(Res("release-public.xml")))return r.ReadToEnd();}
 static string[] Verify(string manifest,string key){
 var a=manifest.Trim().Split('|');int n;
 if(a.Length!=5||a[0]!="CAD6"||a[2].Length!=64||!Int32.TryParse(a[3],out n)||n<1||n>200000000)throw new InvalidDataException("Формат обновления");
 Slot(a[1]);
 using(var rsa=new RSACryptoServiceProvider()){
 rsa.PersistKeyInCsp=false;rsa.FromXmlString(key);
 if(!rsa.VerifyData(Encoding.ASCII.GetBytes(String.Join("|",a,0,4)),"SHA256",Convert.FromBase64String(a[4])))throw new InvalidDataException("Неверная подпись");
 }return a;
 }
 static void Match(string file,string[] a){
 Safe(file);
 if(new FileInfo(file).Length!=Int32.Parse(a[3])||Digest(File.OpenRead(file))!=a[2])throw new InvalidDataException("Повреждён EXE");
 }
 static void Download(string url,Stream output,long limit){
 var request=(HttpWebRequest)WebRequest.Create(url);
 request.UserAgent="AutoCAD-MCP-Manager/6";request.Timeout=30000;request.ReadWriteTimeout=30000;
 using(var response=(HttpWebResponse)request.GetResponse()){
 string host=response.ResponseUri.Host;
 if(response.ResponseUri.Scheme!="https"||(host!="github.com"&&!host.EndsWith(".githubusercontent.com",StringComparison.OrdinalIgnoreCase)))throw new InvalidDataException("Источник обновления");
 using(var input=response.GetResponseStream()){
 byte[] b=new byte[65536];int n;long size=0;
 while((n=input.Read(b,0,b.Length))>0){size+=n;if(size>limit)throw new InvalidDataException("Размер обновления");output.Write(b,0,n);}
 }}}
 static bool Child(string exe,string arg){
 using(var child=Process.Start(new ProcessStartInfo(exe,arg){UseShellExecute=false,CreateNoWindow=true,WorkingDirectory=Path.GetDirectoryName(exe)})){
 if(!child.WaitForExit(900000)){child.Kill();return false;}return child.ExitCode==0;}
 }
 static void Promote(string[] old,string next,Action check){
 if(File.ReadAllText(state)!=String.Join("|",old))throw new IOException("Настройки изменились");
 Atomic(state,String.Join("|",next,old[0],old[2],next,"on"));
 try{check();}
 catch{Atomic(state,String.Join("|",old[0],old[1],old[2],next,"off"));Record("Откат после ошибки "+next);throw;}
 }
 static bool Due(string stamp){
 Safe(stamp);
 if(!File.Exists(stamp))return true;
 var elapsed=DateTime.UtcNow-File.GetLastWriteTimeUtc(stamp);
 var delay=File.ReadAllText(stamp)=="retry"?TimeSpan.FromMinutes(15):TimeSpan.FromHours(6);
 return elapsed<TimeSpan.Zero||elapsed>=delay;
 }
 static void Refresh(bool manual){
 var old=State();if(old==null||old[4]=="off")return;
 string stamp=store+@"\checked";Safe(stamp);
 if(!manual&&!Due(stamp))return;
 try{
 Atomic(stamp,"check");
 ServicePointManager.SecurityProtocol=SecurityProtocolType.Tls12;
 string manifest;
 using(var mem=new MemoryStream()){
 Download(feed+"latest/download/update-v6.txt",mem,4096);
 manifest=Encoding.ASCII.GetString(mem.ToArray());}
 string[] a=Verify(manifest,Key());string v=a[1];
 if(new Version(v)<=new Version(old[3])){Record("Нет новых сборок. "+old[0]);return;}
 string dir=Slot(v);Directory.CreateDirectory(dir);
 string exe=ProgramPath(v),tmp=exe+"."+Guid.NewGuid();
 try{
 using(var f=File.Open(tmp,FileMode.CreateNew,FileAccess.Write,FileShare.None))Download(feed+"download/v"+v+"/"+asset,f,Int32.Parse(a[3]));
 Match(tmp,a);Safe(exe);
 if(File.Exists(exe))File.Replace(tmp,exe,null);else File.Move(tmp,exe);
 Atomic(dir+@"\manifest.txt",manifest);
 if(!Child(exe,"--stage"))throw new IOException("Проверка новой среды не пройдена");
 Match(exe,a);
 Promote(old,v,delegate{
 if(!Child(exe,"--probe"))throw new IOException("После переключения MCP не ответил");
 });
 Record("Готова "+v+". Перезапустите Claude и менеджер.");
 }finally{if(File.Exists(tmp))File.Delete(tmp);}
 }catch(WebException){Atomic(stamp,"retry");throw;}
 }
 static void Stage(bool probe){
 if(!String.Equals(self,ProgramPath(build),StringComparison.OrdinalIgnoreCase))throw new IOException("Неверный путь обновления");
 var slot=Slot(build);var a=Verify(File.ReadAllText(slot+@"\manifest.txt"),Key());Match(self,a);
 if(a[1]!=build)throw new InvalidDataException("Версия не совпадает");
 root=slot+@"\runtime";Safe(root);cfg=slot+@"\mock.json";com=false;
 if(!probe&&!Directory.Exists(root)){
 var tmp=slot+@"\s"+Guid.NewGuid().ToString("N").Substring(0,8);
 try{
 using(var zip=new ZipArchive(Res("payload.zip")))zip.ExtractToDirectory(tmp);
 Run(tmp,"install");Check(tmp);InstallSkill(tmp);Run(tmp,"smoke");Directory.Move(tmp,root);
 }finally{if(Directory.Exists(tmp))Directory.Delete(tmp,true);}
 }
 Check(root);Run(root,"smoke");
 }
 static bool Exclusive(Action action){
 using(var gate=new Mutex(false,@"Local\CADMCP6Release")){
 try{if(!gate.WaitOne(0))return false;}catch(AbandonedMutexException){}
 try{action();return true;}finally{gate.ReleaseMutex();}
 }}
 static bool UpdateCommand(string[] args){
 if(args.Length==2&&args[0]=="--fallback"){
 try{Exclusive(delegate{var a=State();if(a!=null&&a[0]==args[1]&&a[2]==build&&a[0]!=a[2])Rollback(a);});}
 catch(Exception e){Record(e.Message);Environment.ExitCode=1;}
 return true;}
 if(args.Length!=1||!(args[0]=="--refresh"||args[0]=="--stage"||args[0]=="--probe"))return false;
 try{
 Safe(home);journal=home+@"\updates.log";
 if(args[0]=="--refresh")Exclusive(delegate{Refresh(false);});

 else Stage(args[0]=="--probe");
 }catch(Exception e){Record("Обновление не применено. "+e.Message);Environment.ExitCode=1;}
 return true;
 }
 static void Rollback(string[] a){
 if(a[0]==a[1])throw new IOException("Нет предыдущей сборки.");
 if(File.ReadAllText(state)!=String.Join("|",a))throw new IOException("Сборка уже изменилась");
 if(!File.Exists(Runtime(a[1],a[2])+@"\skills_host.py")||!File.Exists(ProgramPath(a[1])))throw new IOException("Не найдена резервная версия");
 Atomic(state,String.Join("|",a[1],a[0],a[2],a[3],"off"));
 Record("Выбрана "+a[1]+". Обновления приостановлены.");
 }
}
