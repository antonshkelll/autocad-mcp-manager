using System;
using System.IO;
using System.IO.Compression;
using System.Diagnostics;
using System.Reflection;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Markup;
using System.Windows.Media;
using System.Threading;
using System.Text;
using System.Security.Cryptography;
[assembly: AssemblyTitle("AutoCAD MCP Manager")]
[assembly: AssemblyDescription("AutoCAD MCP Manager · Version 6")]
[assembly: AssemblyProduct("AutoCAD MCP Manager")]
[assembly: AssemblyVersion("6.0.3.0")]
[assembly: AssemblyFileVersion("6.0.3.0")]
partial class Manager {
 static string local=Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),home=local+@"\AutoCAD MCP Manager 6",root,journal,cfg,verdict;
 static bool busy,mock,com;
 static string mode="";
 static Window w;
 static T Get<T>(string n){return (T)w.FindName(n);}
 static Stream Res(string n){return Assembly.GetExecutingAssembly().GetManifestResourceStream(n);}
 static void Show(string title,string hint,string foot){
 w.Dispatcher.Invoke(new Action(delegate{
 Get<TextBlock>("title").Text=title;Get<TextBlock>("hint").Text=hint;Get<TextBlock>("foot").Text=foot;
 }));}
 static void Log(string s){
 if(string.IsNullOrEmpty(s))return;
 if(w==null){Record(s);return;}
 if(s.StartsWith("LINK|")){var a=s.Split('|');w.Dispatcher.Invoke(new Action(delegate{
 var label=Get<TextBlock>(a[1]);if(label!=null){label.Text=a[2];label.Foreground=a[2].StartsWith("Готов")?Brushes.Aquamarine:Brushes.LightSteelBlue;}
 }));}
 if(s.StartsWith("MODE "))mode=s=="MODE WRITE"?"Редактирование":"Только чтение";
 if(s.StartsWith("RESULT "))verdict=s.Substring(7);
 if(s=="STEP DXF")Show("Проверяем чертёж","Создаём тестовую деталь и сверяем размеры в отдельном DXF. Ваш DWG не изменяется.","Экспорт DXF и PDF");
 if(s=="STEP CONFIG")Show("Проверяем Claude","Сверяем настройки и ответ локального сервера.","Claude Desktop");
 if(s=="STEP CAD")Show("Проверяем AutoCAD","Читаем сведения об открытом DWG через MCP.","Только чтение");
 if(s.Contains("/81 "))Show("Готовим подключение","Загружаем и проверяем компоненты. Это нужно только при первой установке или восстановлении.",s.Split(' ')[0]);
 lock(w){try{File.AppendAllText(journal,DateTime.Now+" "+s+"\r\n",Encoding.UTF8);}catch{}}
 }
 static void Safe(string path){
 if((Directory.Exists(path)||File.Exists(path))&&(File.GetAttributes(path)&FileAttributes.ReparsePoint)!=0)throw new IOException("Обнаружена ссылка вместо папки или файла. Операция остановлена.");
 }
 static void Check(string dir){
 Safe(dir);
 using(var zip=new ZipArchive(Res("payload.zip")))
 using(var alg=SHA256.Create()){
 foreach(var e in zip.Entries){
 string p=Path.Combine(dir,e.FullName);
 Safe(p);
 using(var stream=e.Open())using(var file=File.OpenRead(p))
 if(!Convert.ToBase64String(alg.ComputeHash(stream)).Equals(Convert.ToBase64String(alg.ComputeHash(file))))throw new IOException("Изменены файлы программы. Выберите восстановление.");
 }}
 using(var sr=new StreamReader(Res("hashes.txt"))){
 var list=sr.ReadToEnd().Split(new[]{'\n'},StringSplitOptions.RemoveEmptyEntries);
 System.Threading.Tasks.Parallel.ForEach(list,new System.Threading.Tasks.ParallelOptions{MaxDegreeOfParallelism=6},line=>{
 string file=Path.Combine(dir,@"Lib\site-packages",line.Substring(65).TrimEnd());
 Safe(file);
 using(var alg=SHA256.Create())using(var f=File.OpenRead(file))
 if(BitConverter.ToString(alg.ComputeHash(f)).Replace("-","").ToLowerInvariant()!=line.Substring(0,64))throw new IOException("Нарушена целостность библиотек.");
 });}
 }
 static void Run(string dir,string act){
 string name="check-"+Guid.NewGuid()+".py",path=Path.Combine(dir,name);
 try{
 using(var from=Res("manager.py"))using(var to=File.Open(path,FileMode.CreateNew,FileAccess.Write))from.CopyTo(to);
 var info=new ProcessStartInfo(dir+@"\python.exe","-B -X utf8 "+name+" "+act+" \""+cfg+"\" "+(com?"com":"ezdxf")){
 WorkingDirectory=dir,UseShellExecute=false,CreateNoWindow=true,RedirectStandardOutput=true,RedirectStandardError=true,StandardOutputEncoding=Encoding.UTF8,StandardErrorEncoding=Encoding.UTF8};
 if(!mock&&w!=null)info.EnvironmentVariables["CAD6_BASE"]=home;
 using(var p=new Process{StartInfo=info}){
 p.OutputDataReceived+=(s,e)=>Log(e.Data);p.ErrorDataReceived+=(s,e)=>Log(e.Data);
 p.Start();p.BeginOutputReadLine();p.BeginErrorReadLine();
 if(!p.WaitForExit(600000)){p.Kill();throw new IOException("Время ожидания истекло. Проверьте интернет и повторите.");}
 p.WaitForExit();
 if(p.ExitCode!=0)throw new IOException(act=="install"?"Не удалось загрузить компоненты. Проверьте интернет и повторите.":"Не удалось выполнить проверку. Откройте журнал в меню.");
 }}finally{File.Delete(path);}
 }
 static bool Previous(string name,string hash){
 switch(name){
 case "office_ru.py":return hash=="47BAB3729435557FFE1BD55652638FA0326B3C2FCB68481B1E851E7943600D99";
 case "lira_bridge.py":return hash=="E632E14D5686501C37A8D46EF1990CC8A3836A40A7A4136E78B01F629239BA83";
 case "roof.py":return hash=="7C65702F491A6F4BEBD8847AB7766A41384AB32925B6DC66102E391C2E8C8348"||hash=="913BF567F24EEF940DF646AB36FAFDD5F7213B37E3DA20140C26A74370FDF17A";
 case "drawing_ru.py":return hash=="CC1D762E1B9825E54D9945493840DECFCA4CCFF439B6CB6D95F70E6B6C7E47B6";
 case "engineering_ru.py":return hash=="9582202633EC4CD83716702509CD516C61EA943984131FF477DC06F7949938FB"||hash=="5B10C5E906504A6B3CFD0207688B32081CB1EAC358EC31EC8F7157DC1BC8CBC0"||hash=="753F1E05D3E899E6109FAE36F8BC18B212AACF526DC33035DCD08AE3EC5D6246"||hash=="02C01EEE5117E6833A5341C8A6B47501198AB0EC944EBFD58DEEEB8391C28944";
 case "integrations.py":return hash=="AD1D0C85CF5226C05E285C0ECCA4074A63F86881B378B036FA14B37584FFC6A2"||hash=="0308932C70C835DEC84A973586602B2A12F4FDEF0569F0AF113D0222639789BB";
 case "native_bridge.py":return hash=="15361D41496438A7AC7D5F2AFF4BF4C7BC57A8C528C0EF29F11510A0DF7EA2E8"||hash=="67A86141FC0477F58CCAAD1952B8454265DA05BA5215B529064C3835F883D0A4";
 case "quantities.py":return hash=="F16104EE3ED8313C7F6C4A1AFB456A3B69F2A5C45A4A996804F23F3CD3989545";
 case "scene6.py":return hash=="01472D8AA4205C1EAA17BA9FA20AE0EEA8063A2B3475743936539D461E8CBFDB";
 case "skills_host.py":return hash=="254C505CD9A9D7F38EA08CB2D2CD6AA3FABA2060FD6A82573A95DF06E4657BC7"||hash=="3BEA103B015006195998D9EED8FA1091D37F95D4B224C019D17379691673A91C"||hash=="4C6E8562D6458E06E362ED5D780B449904FB97255AB1A632CFE45184172BE5D6"||hash=="4D0C8F31B6CBA806AD5697240B72B41A3AEC8C22955E66BD4F74668B870A0A4D"||hash=="5BE93D2CDBCCF3FA77D5F86C368D8F54089B725FCCEA09F76CB15D34B25A6289"||hash=="74AE8D9411459BA15FDCE8A23FF3073F8C99B8FB4DDF9C8A8D279E6C041DF43D"||hash=="8841E84A74EA79D1CF2FADB68BD261F818E177B06321E0ED099C7955CA206E38"||hash=="96747741055FB97A1E2EAB5EA204AFA19660EBB569E04BE8353884ED7EB96525";
 case "CadMcp6.dll":return hash=="1ADA6B6C57D6A40E810347677D5FB9D11C14D1A69952D8A19B6841DFC7120DB6";
 default:return false;
 }}
 static string Digest(Stream input){
 using(input)using(var sha=SHA256.Create())return BitConverter.ToString(sha.ComputeHash(input)).Replace("-","");
 }
 static void Sync(string dir,string[] names,bool bundle,bool remove,bool inspect){
 Safe(dir);
 string[] paths=new string[names.Length],previous=new string[names.Length],backup=new string[names.Length];
 bool[] change=new bool[names.Length];
 for(int i=0;i<names.Length;i++){
 var name=names[i];
 var path=paths[i]=Path.Combine(dir,bundle&&name.EndsWith(".dll")?@"Contents\"+name:name);
 Safe(path);
 if(!File.Exists(path)){change[i]=!remove;continue;}
 var old=previous[i]=Digest(File.OpenRead(path));
 bool current=old==Digest(Res(name));
 if(!current&&!Previous(name,old))throw new IOException("Изменён файл "+name+". Сохраните локальные изменения и проверьте установку.");
 change[i]=remove||!current;
 if(change[i]&&!mock){
 if(bundle&&Process.GetProcessesByName("acad").Length>0)throw new IOException("Сохраните DWG и закройте AutoCAD для замены расширения. Затем повторите проверку.");
 if(!bundle&&Process.GetProcessesByName("claude").Length>0)throw new IOException("Выйдите из Claude через трей для замены компонентов V6. Затем повторите проверку.");
 }}
 if(inspect)return;
 if(!remove)Directory.CreateDirectory(bundle?Path.Combine(dir,"Contents"):dir);
 int completed=0;
 try{
 for(int i=0;i<names.Length;i++){
 if(!change[i])continue;
 var path=paths[i];Safe(path);
 var tmp=path+"."+Guid.NewGuid();
 if(previous[i]!=null){
 if(Digest(File.OpenRead(path))!=previous[i])throw new IOException("Файлы изменились во время установки.");
 backup[i]=tmp+".bak";
 }
 if(remove)File.Move(path,backup[i]);
 else try{
 using(var f=File.Open(tmp,FileMode.CreateNew,FileAccess.Write))using(var src=Res(names[i]))src.CopyTo(f);
 if(previous[i]==null)File.Move(tmp,path);
 else File.Replace(tmp,path,backup[i]);
 }finally{if(File.Exists(tmp))File.Delete(tmp);}
 completed=i+1;
 if(!remove&&Digest(File.OpenRead(path))!=Digest(Res(names[i])))throw new IOException("Ошибка записи компонента.");
 }
 }catch{
 for(int i=completed-1;i>=0;i--)if(change[i]){
 if(backup[i]==null)File.Delete(paths[i]);
 else if(remove)File.Move(backup[i],paths[i]);
 else File.Replace(backup[i],paths[i],null);
 }
 throw;
 }
 if(remove)foreach(var b in backup)if(b!=null)File.Delete(b);
 }
 static void InstallSkill(string dir){
 Sync(dir,new[]{"quantities.py","roof.py","nano24.py","review24.py","lira_tools.zip","lira_bridge.py","engineering_ru.py","office_ru.py","drawing_ru.py","standards_ru.json","skills_host.py","integrations.py","cad_skills.zip","scene6.py","Revit6.cs","attribution.zip","spds-autocad.zip","spds_bridge.py","native_bridge.py"},false,false,false);
 }
 static void Bundle(bool remove,bool inspect=false){
 string p=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData),@"Autodesk\ApplicationPlugins\CadMcp6.bundle");
 if(mock)p=home+@"\CadMcp6.bundle";
 Safe(p);Safe(p+@"\Contents");
 Sync(p,new[]{"CadMcp6.dll","PackageContents.xml"},true,remove,inspect);
 }
 static void Prepare(bool repair){
 Show("Проверяем компоненты","Сверяем файлы программы с контрольными суммами.","Подготовка среды");
 Safe(root);
 if(!repair&&Directory.Exists(root)){Check(root);InstallSkill(root);return;}
 string stage=home+"\\stage-"+Guid.NewGuid(),previous=stage+"-old";
 try{
 using(var zip=new ZipArchive(Res("payload.zip")))zip.ExtractToDirectory(stage);
 Run(stage,"install");Check(stage);InstallSkill(stage);
 if(Directory.Exists(root))Directory.Move(root,previous);
 try{Directory.Move(stage,root);}catch{if(Directory.Exists(previous))Directory.Move(previous,root);throw;}
 if(Directory.Exists(previous))Directory.Delete(previous,true);
 }finally{if(Directory.Exists(stage))Directory.Delete(stage,true);}
 }
 static void Outcome(){
 string detail="Подробности в меню •••";
 switch(verdict){
 case "EDIT":Show("Чтение DWG проверено","Разрешены 3D и редактирование. Проверьте создание тела на копии чертежа.","Проверка не изменяла DWG");break;
 case "PASS":Show("Подключено для чтения","Claude запросил инструменты. Менеджер прочитал открытый DWG через MCP.","Для записи нажмите «Разрешить редактирование»");break;
 case "RESTART":case "OFFRESTART":Show(mode+" · перезапустите Claude","Выйдите из Claude через трей. Откройте Claude заново и повторите проверку.",verdict=="RESTART"?"Оставьте копию DWG в AutoCAD открытой":"Можно работать без AutoCAD.");break;
 case "NOCLIENT":Show("Нет ответа Claude","Полностью закройте Claude через значок в трее и откройте снова. Затем повторите проверку.",detail);break;
 case "NOCAD":Show("AutoCAD не ответил","Остальные модули доступны по своим статусам. Для AutoCAD проверьте открытый DWG.",detail);break;
 case "CONFIG":Show("Проверьте настройки Claude","Не удалось безопасно настроить подключение. Закройте Claude и повторите проверку.",detail);break;
 case "ABSENT":Show("Откройте Claude Desktop","Войдите в Claude Desktop. Если программы нет, скачайте её через меню •••.","Автономный тест пройден");break;
 case "DEMO":Show("Тест DXF пройден","Два сервера проверили геометрию. Пример PDF доступен в меню •••.","Связь с Claude и AutoCAD не проверялась");break;
 case "OFFLINE":Show("DXF · "+mode,"Работайте с доступными модулями из списка. Для ЛИРЫ уточните возможности в чате.",detail);break;
 case "REMOVED":Show("Подключение удалено","Чертежи и резервные копии настроек сохранены.","");break;
 default:Show("Ошибка проверки","Откройте журнал или выберите «Восстановить» в меню •••.",detail);break;
 }}
 static void Start(string act){
 if(busy)return;
 bool repair=act=="fix",remove=act=="remove";
 if((repair||remove)&&Process.GetProcessesByName("claude").Length>0){MessageBox.Show("Сначала выйдите из Claude через значок в трее.");return;}
 if((repair||remove||act=="write")&&MessageBox.Show(act=="write"?"Разрешить Claude создавать файлы и редактировать чертежи? Используйте копии.":remove?"Удалить среду и подключение? Отчёты и резервные копии останутся.":"Установить компоненты заново и проверить подключение?","AutoCAD MCP Manager",MessageBoxButton.YesNo)!=MessageBoxResult.Yes)return;
 busy=true;verdict="";
 foreach(var id in new[]{"acad","blender","ifc","revit","nano","lira"}){Get<TextBlock>(id).Text="Ожидает проверки";Get<TextBlock>(id).Foreground=Brushes.LightSteelBlue;}
 Get<Button>("write").IsEnabled=Get<Button>("go").IsEnabled=Get<Button>("menu").IsEnabled=false;Get<Button>("go").Content="Проверяем…";Get<ProgressBar>("bar").IsIndeterminate=true;
 ThreadPool.QueueUserWorkItem(delegate{
 try{
 string store=local+@"\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming\Claude",classic=Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData)+@"\Claude";
 string file=@"\claude_desktop_config.json";
 cfg=(File.Exists(store+file)||(!File.Exists(classic+file)&&Directory.Exists(store))?store:classic)+file;
 com=Type.GetTypeFromProgID("AutoCAD.Application")!=null;
 if(mock){cfg=home+@"\mock.json";File.WriteAllText(cfg,"{\"preferences\":{\"sample\":true}}");com=false;}
 if(remove&&!Directory.Exists(root))throw new IOException("Среда ещё не установлена.");
 bool useBundle=!mock&&act!="demo"&&(remove||Type.GetTypeFromProgID("AutoCAD.Application.24")!=null||Type.GetTypeFromProgID("AutoCAD.Application.24.0")!=null);
 if(useBundle)Bundle(remove,true);
 Prepare(repair);
 if(mock){Bundle(false);Bundle(true);}
 else if(useBundle&&!remove)Bundle(false);
 if(mock){
 Run(root,"apply");if(verdict!="OFFRESTART")throw new IOException("Config test failed "+verdict);
 Run(root,"apply");if(verdict!="NOCLIENT")throw new IOException("Client check failed "+verdict);
 Run(root,"remove");if(!File.ReadAllText(cfg).Contains("sample"))throw new IOException("Settings");Log("SELFTEST OK");}
 else{
 if(act!="demo"&&act!="remove"&&!File.Exists(cfg)&&!Directory.Exists(store)&&!Directory.Exists(classic))act="absent";
 Run(root,repair?"apply":act);
 if(!remove&&act!="demo"&&act!="absent"&&verdict!="CONFIG"&&verdict!="DXFERR"&&!File.Exists(state)){Bootstrap();RequestUpdate(false);}
 if(remove&&verdict=="REMOVED"){Bundle(true);if(File.Exists(state))File.Delete(state);Directory.Delete(root,true);if(root!=home+@"\runtime"&&Directory.Exists(home+@"\runtime"))Directory.Delete(home+@"\runtime",true);}
 Outcome();}
 }catch(Exception e){Log(e.ToString());if(mock)Environment.ExitCode=1;Show("Проверка остановлена",e is IOException&&e.GetType()==typeof(IOException)&&e.Message.Length<105?e.Message:"Проверьте журнал и выберите «Восстановить» в меню •••.","Данные проверки в журнале");}
 w.Dispatcher.Invoke(new Action(delegate{busy=false;Get<Button>("write").IsEnabled=Get<Button>("go").IsEnabled=Get<Button>("menu").IsEnabled=true;Get<Button>("go").Content="Проверить";Get<ProgressBar>("bar").IsIndeterminate=false;if(mock)w.Close();}));
 });
 }
 static void Item(ContextMenu m,string label,Action run){var i=new MenuItem{Header=label};i.Click+=(s,e)=>{try{run();}catch(Exception x){MessageBox.Show(x.Message);}};m.Items.Add(i);}
 static void Open(string file){string path=Path.Combine(home,file);if(!File.Exists(path)){MessageBox.Show("Сначала выполните проверку.");return;}if(file.EndsWith(".pdf"))Process.Start(path);else Process.Start(Path.Combine(Environment.SystemDirectory,"notepad.exe"),"\""+path+"\"");}
 [STAThread] static void Main(string[] args){
 try{
 if(UpdateCommand(args))return;
 mock=args.Length==1&&args[0]=="--selftest";
 if(!mock&&Redirect())return;
 bool first;using(var mutex=new Mutex(true,mock?"Local\\CADMCPTest4":"Local\\CADMCPManager02",out first)){
 if(!first){MessageBox.Show("Закройте предыдущее окно AutoCAD MCP Manager и запустите эту версию снова.");return;}
 w=(Window)XamlReader.Load(Res("ui.xaml"));
 if(mock)home=Path.Combine(Path.GetTempPath(),"CAD-Test-"+Guid.NewGuid());
 Safe(home);Directory.CreateDirectory(home);if(root==null)root=home+@"\runtime";journal=home+@"\manager.log";
 Get<TextBlock>("version").Text="Claude Desktop  /  MCP  /  Version 6  ·  "+build;
 var m=new ContextMenu();if(!mock){UpdateMenu(m);WatchUpdates();}
 Item(m,"Открыть отчёт",()=>Open("report.txt"));Item(m,"Открыть журнал",()=>Open("manager.log"));
 Item(m,"Показать пример PDF",()=>Open("demo-plate.pdf"));Item(m,"Тест без AutoCAD",()=>Start("demo"));
 m.Items.Add(new Separator());
 Item(m,"Разрешить 3D и редактирование…",()=>Start("write"));Item(m,"Только чтение",()=>Start("read"));
 Item(m,"Скачать Claude Desktop",()=>Process.Start("https://claude.ai/download"));
 Item(m,"Восстановить…",()=>Start("fix"));Item(m,"Удалить…",()=>Start("remove"));
 Get<Button>("menu").Click+=(s,e)=>{m.PlacementTarget=Get<Button>("menu");m.IsOpen=true;};
 Get<Button>("write").Click+=(s,e)=>Start("write");
 Get<Button>("go").Click+=(s,e)=>Start("apply");
 if(mock)w.Loaded+=(s,e)=>Start("apply");
 w.Closing+=(s,e)=>{e.Cancel=busy;};w.ShowDialog();}
 }catch(Exception ex){if(!mock)MessageBox.Show(ex.Message,"AutoCAD MCP Manager");Environment.ExitCode=1;}
 }
}
