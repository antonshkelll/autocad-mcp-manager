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
[assembly: AssemblyVersion("6.0.0.0")]
[assembly: AssemblyFileVersion("6.0.0.0")]
class Manager {
 static string local=Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),home=local+@"\AutoCAD MCP Manager 6",root,journal,cfg,verdict;
 static bool busy,mock,com;
 static Window w;
 static T Get<T>(string n){return (T)w.FindName(n);}
 static Stream Res(string n){return Assembly.GetExecutingAssembly().GetManifestResourceStream(n);}
 static void Show(string title,string hint,string foot){
 w.Dispatcher.Invoke(new Action(delegate{
 Get<TextBlock>("title").Text=title;Get<TextBlock>("hint").Text=hint;Get<TextBlock>("foot").Text=foot;
 }));}
 static void Log(string s){
 if(string.IsNullOrEmpty(s))return;
 if(s.StartsWith("LINK|")){var a=s.Split('|');w.Dispatcher.Invoke(new Action(delegate{
 var label=Get<TextBlock>(a[1]);if(label!=null){label.Text=a[2];label.Foreground=a[2].StartsWith("Готов")?Brushes.Aquamarine:Brushes.LightSteelBlue;}
 }));}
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
 using(var p=new Process{StartInfo=info}){
 p.OutputDataReceived+=(s,e)=>Log(e.Data);p.ErrorDataReceived+=(s,e)=>Log(e.Data);
 p.Start();p.BeginOutputReadLine();p.BeginErrorReadLine();
 if(!p.WaitForExit(600000)){p.Kill();throw new IOException("Время ожидания истекло. Проверьте интернет и повторите.");}
 p.WaitForExit();
 if(p.ExitCode!=0)throw new IOException(act=="install"?"Не удалось загрузить компоненты. Проверьте интернет и повторите.":"Не удалось выполнить проверку. Откройте журнал в меню.");
 }}finally{File.Delete(path);}
 }
 static void InstallSkill(string dir){
 foreach(string name in new[]{"quantities.py","engineering_ru.py","office_ru.py","drawing_ru.py","standards_ru.json","skills_host.py","integrations.py","cad_skills.zip","scene6.py","Revit6.cs","attribution.zip","spds-autocad.zip","spds_bridge.py","native_bridge.py"}){
 string target=Path.Combine(dir,name);Safe(target);
 if((name=="native_bridge.py"||name=="skills_host.py")&&File.Exists(target)){
 string hash;
 using(var alg=SHA256.Create())using(var current=File.OpenRead(target))hash=BitConverter.ToString(alg.ComputeHash(current)).Replace("-","");
 if((name=="skills_host.py"&&hash=="96747741055FB97A1E2EAB5EA204AFA19660EBB569E04BE8353884ED7EB96525")||(name=="native_bridge.py"&&hash=="67A86141FC0477F58CCAAD1952B8454265DA05BA5215B529064C3835F883D0A4")){
 string stage=target+"."+Guid.NewGuid();
 try{using(var r=Res(name))using(var f=File.Open(stage,FileMode.CreateNew,FileAccess.Write))r.CopyTo(f);
 File.Replace(stage,target,target+"."+Guid.NewGuid()+".bak");}
 finally{if(File.Exists(stage))File.Delete(stage);}
 }
 }
 using(var input=Res(name)){
 if(File.Exists(target)){
 using(var sha=SHA256.Create())using(var current=File.OpenRead(target)){
 if(Convert.ToBase64String(sha.ComputeHash(input))!=Convert.ToBase64String(sha.ComputeHash(current)))throw new IOException("Файлы СПДС изменены. Выберите восстановление.");
 }
 }else{
 string tmp=target+"."+Guid.NewGuid();
 try{using(var output=File.Open(tmp,FileMode.CreateNew,FileAccess.Write))input.CopyTo(output);File.Move(tmp,target);}
 finally{if(File.Exists(tmp))File.Delete(tmp);}
 }
 }
 }
 }
 static void Bundle(bool remove){
 string p=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData),@"Autodesk\ApplicationPlugins\CadMcp6.bundle");
 if(mock)p=home+@"\CadMcp6.bundle";
 Safe(p);Safe(p+@"\Contents");
 if(!remove)Directory.CreateDirectory(p+@"\Contents");
 foreach(var n in new[]{"CadMcp6.dll","PackageContents.xml"}){
 string path=p+(n.EndsWith(".dll")?@"\Contents\":@"\")+n;
 Safe(path);
 using(var src=Res(n)){
 if(File.Exists(path)){
 using(var sha=SHA256.Create())using(var current=File.OpenRead(path)){
 if(!Convert.ToBase64String(sha.ComputeHash(src)).Equals(Convert.ToBase64String(sha.ComputeHash(current))))throw new IOException("Конфликт файлов CadMcp6.bundle. Проверьте папку расширения.");
 }
 if(remove)File.Delete(path);
 }else if(!remove){
 string tmp=path+"."+Guid.NewGuid();
 try{using(var f=File.Open(tmp,FileMode.CreateNew,FileAccess.Write))src.CopyTo(f);File.Move(tmp,path);}
 finally{if(File.Exists(tmp))File.Delete(tmp);}
 }
 }}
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
 case "PASS":Show("Подключено для чтения","Claude запросил инструменты. Менеджер прочитал открытый DWG через MCP.","Проверка пройдена");break;
 case "RESTART":case "OFFRESTART":Show("Перезапустите Claude","Выйдите из Claude через трей. Для новых 3D-команд сохраните DWG и перезапустите также AutoCAD 2021.",verdict=="RESTART"?"После перезапуска откройте копию DWG":"DXF доступен. AutoCAD COM не найден.");break;
 case "NOCLIENT":Show("Нет ответа Claude","Полностью закройте Claude через значок в трее и откройте снова. Затем повторите проверку.",detail);break;
 case "NOCAD":Show("Нет ответа AutoCAD","Откройте копию DWG в AutoCAD. Завершите текущую команду и повторите проверку.",detail);break;
 case "CONFIG":Show("Проверьте настройки Claude","Не удалось безопасно настроить подключение. Закройте Claude и повторите проверку.",detail);break;
 case "ABSENT":Show("Откройте Claude Desktop","Войдите в Claude Desktop. Если программы нет, скачайте её через меню •••.","Автономный тест пройден");break;
 case "DEMO":Show("Тест DXF пройден","Два сервера проверили геометрию. Пример PDF доступен в меню •••.","Связь с Claude и AutoCAD не проверялась");break;
 case "OFFLINE":Show("AutoCAD не обнаружен","Claude и DXF работают. Запустите полную версию AutoCAD для Windows и повторите проверку.",detail);break;
 case "REMOVED":Show("Подключение удалено","Чертежи и резервные копии настроек сохранены.","");break;
 default:Show("Ошибка проверки","Откройте журнал или выберите «Восстановить» в меню •••.",detail);break;
 }}
 static void Start(string act){
 if(busy)return;
 bool repair=act=="fix",remove=act=="remove";
 if((repair||remove)&&Process.GetProcessesByName("claude").Length>0){MessageBox.Show("Сначала выйдите из Claude через значок в трее.");return;}
 if((repair||remove||act=="write")&&MessageBox.Show(act=="write"?"Разрешить Claude редактирование, включая 3D в AutoCAD? Сначала используйте копию DWG.":remove?"Удалить среду и подключение? Отчёты и резервные копии останутся.":"Установить компоненты заново и проверить подключение?","AutoCAD MCP Manager",MessageBoxButton.YesNo)!=MessageBoxResult.Yes)return;
 busy=true;verdict="";
 foreach(var id in new[]{"acad","blender","ifc","revit"}){Get<TextBlock>(id).Text="Ожидает проверки";Get<TextBlock>(id).Foreground=Brushes.LightSteelBlue;}
 Get<Button>("go").IsEnabled=Get<Button>("menu").IsEnabled=false;Get<Button>("go").Content="Проверяем…";Get<ProgressBar>("bar").IsIndeterminate=true;
 ThreadPool.QueueUserWorkItem(delegate{
 try{
 string store=local+@"\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming\Claude",classic=Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData)+@"\Claude";
 string file=@"\claude_desktop_config.json";
 cfg=(File.Exists(store+file)||(!File.Exists(classic+file)&&Directory.Exists(store))?store:classic)+file;
 com=Type.GetTypeFromProgID("AutoCAD.Application")!=null;
 if(mock){cfg=home+@"\mock.json";File.WriteAllText(cfg,"{\"preferences\":{\"sample\":true}}");com=false;}
 if(remove&&!Directory.Exists(root))throw new IOException("Среда ещё не установлена.");
 Prepare(repair);
 if(mock){Bundle(false);Bundle(true);}
 else if(!remove&&act!="demo"&&(Type.GetTypeFromProgID("AutoCAD.Application.24")!=null||Type.GetTypeFromProgID("AutoCAD.Application.24.0")!=null))Bundle(false);
 if(mock){
 Run(root,"apply");if(verdict!="OFFRESTART")throw new IOException("Config test failed "+verdict);
 Run(root,"apply");if(verdict!="NOCLIENT")throw new IOException("Client check failed "+verdict);
 Run(root,"remove");if(!File.ReadAllText(cfg).Contains("sample"))throw new IOException("Settings");Log("SELFTEST OK");}
 else{
 if(act!="demo"&&act!="remove"&&!File.Exists(cfg)&&!Directory.Exists(store)&&!Directory.Exists(classic))act="absent";
 Run(root,repair?"apply":act);
 if(remove&&verdict=="REMOVED"){Bundle(true);Directory.Delete(root,true);}
 Outcome();}
 }catch(Exception e){Log(e.ToString());if(mock)Environment.ExitCode=1;Show("Проверка остановлена",e is IOException&&e.GetType()==typeof(IOException)&&e.Message.Length<105?e.Message:"Проверьте журнал и выберите «Восстановить» в меню •••.","Данные проверки в журнале");}
 w.Dispatcher.Invoke(new Action(delegate{busy=false;Get<Button>("go").IsEnabled=Get<Button>("menu").IsEnabled=true;Get<Button>("go").Content="Проверить";Get<ProgressBar>("bar").IsIndeterminate=false;if(mock)w.Close();}));
 });
 }
 static void Item(ContextMenu m,string label,Action run){var i=new MenuItem{Header=label};i.Click+=(s,e)=>{try{run();}catch(Exception x){MessageBox.Show(x.Message);}};m.Items.Add(i);}
 static void Open(string file){string path=Path.Combine(home,file);if(!File.Exists(path)){MessageBox.Show("Сначала выполните проверку.");return;}if(file.EndsWith(".pdf"))Process.Start(path);else Process.Start(Path.Combine(Environment.SystemDirectory,"notepad.exe"),"\""+path+"\"");}
 [STAThread] static void Main(string[] args){
 try{
 mock=args.Length==1&&args[0]=="--selftest";
 bool first;using(var mutex=new Mutex(true,mock?"Local\\CADMCPTest4":"Local\\CADMCPManager02",out first)){
 if(!first){MessageBox.Show("Закройте предыдущее окно AutoCAD MCP Manager и запустите эту версию снова.");return;}
 w=(Window)XamlReader.Load(Res("ui.xaml"));
 if(mock)home=Path.Combine(Path.GetTempPath(),"CAD-Test-"+Guid.NewGuid());
 Safe(home);Directory.CreateDirectory(home);root=home+@"\runtime";journal=home+@"\manager.log";
 var m=new ContextMenu();
 Item(m,"Открыть отчёт",()=>Open("report.txt"));Item(m,"Открыть журнал",()=>Open("manager.log"));
 Item(m,"Показать пример PDF",()=>Open("demo-plate.pdf"));Item(m,"Тест без AutoCAD",()=>Start("demo"));
 m.Items.Add(new Separator());
 Item(m,"Разрешить 3D и редактирование…",()=>Start("write"));Item(m,"Только чтение",()=>Start("read"));
 Item(m,"Скачать Claude Desktop",()=>Process.Start("https://claude.ai/download"));
 Item(m,"Восстановить…",()=>Start("fix"));Item(m,"Удалить…",()=>Start("remove"));
 Get<Button>("menu").Click+=(s,e)=>{m.PlacementTarget=Get<Button>("menu");m.IsOpen=true;};
 Get<Button>("go").Click+=(s,e)=>Start("apply");
 if(mock)w.Loaded+=(s,e)=>Start("apply");
 w.Closing+=(s,e)=>{e.Cancel=busy;};w.ShowDialog();}
 }catch(Exception ex){if(!mock)MessageBox.Show(ex.Message,"AutoCAD MCP Manager");Environment.ExitCode=1;}
 }
}
