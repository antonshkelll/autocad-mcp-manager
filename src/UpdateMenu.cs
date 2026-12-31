using System;
using System.IO;
using System.Windows;
using System.Windows.Controls;
using System.Threading;
using System.Diagnostics;
partial class Manager {
 static void WatchUpdates(){
 var timer=new System.Windows.Threading.DispatcherTimer{Interval=TimeSpan.FromMinutes(1)};
 timer.Tick+=(s,e)=>RequestUpdate(false);
 w.Closed+=(s,e)=>timer.Stop();
 timer.Start();RequestUpdate(false);
 }
 static void RequestUpdate(bool manual){
 if(mock||!File.Exists(state))return;
 if(!manual){
 try{var current=State();if(current==null||current[4]!="on"||!Due(store+@"\checked"))return;
 Process.Start(new ProcessStartInfo(ProgramPath(current[0]),"--refresh"){UseShellExecute=false,CreateNoWindow=true});}
 catch(Exception e){Record(e.Message);}return;
 }
 if(busy){MessageBox.Show("Подождите завершения проверки.");return;}
 busy=true;Get<Button>("go").IsEnabled=false;
 Show("Проверяем обновления","Сверяем подпись и готовим отдельную копию.","Текущая установка сохранена");
 ThreadPool.QueueUserWorkItem(delegate{
 string result;
 try{
 if(!Exclusive(delegate{Refresh(true);}))result="Проверка уже выполняется.";
 else{var a=State();result=a[4]=="off"?"Сначала включите автообновление.":a[0]==build?"Установлена актуальная сборка "+build:"Выбрана "+a[0]+". Перезапустите Claude и менеджер.";}
 }catch(Exception e){result="Текущая версия сохранена. "+e.Message;Record(result);}
 w.Dispatcher.BeginInvoke(new Action(delegate{busy=false;Get<Button>("go").IsEnabled=true;Show("Обновления",result,"Подробности в журнале обновлений");}));
 });
 }
 static void UpdateMenu(ContextMenu menu){
 var x=State();
 Item(menu,"Проверить обновления",()=>{if(!File.Exists(state))MessageBox.Show("Сначала нажмите «Проверить».");else RequestUpdate(true);});
 var toggle=new MenuItem{Header="Автообновление",IsChecked=x==null||x[4]=="on"};
 toggle.Click+=(s,e)=>{try{
 if(!Exclusive(delegate{var a=State();if(a==null)throw new IOException("Сначала нажмите «Проверить».");
 a[4]=a[4]=="on"?"off":"on";Atomic(state,String.Join("|",a));toggle.IsChecked=a[4]=="on";}))MessageBox.Show("Обновление уже выполняется.");
 }catch(Exception ex){MessageBox.Show(ex.Message);}};menu.Items.Add(toggle);
 Item(menu,"Вернуться к предыдущей сборке",()=>{try{
 if(!Exclusive(delegate{var a=State();if(a==null||a[0]==a[1])throw new IOException("Резервная сборка появится после обновления.");
 if(MessageBox.Show("Выбрать "+a[1]+" вместо "+a[0]+" и приостановить автообновление?","Version 6",MessageBoxButton.YesNo)==MessageBoxResult.Yes){
 Rollback(a);toggle.IsChecked=false;MessageBox.Show("Перезапустите Claude и менеджер.");}}))MessageBox.Show("Дождитесь завершения обновления.");}catch(Exception ex){MessageBox.Show(ex.Message);}});
 Item(menu,"Журнал обновлений",()=>Open("updates.log"));
 menu.Items.Add(new Separator());
 }
 static bool Redirect(){
 var a=State();if(a==null)return false;
 string v=a[0];var path=ProgramPath(v);
 if(v!=a[2]){
 try{
 var file=Slot(v)+@"\manifest.txt";Safe(file);
 var info=Verify(File.ReadAllText(file),Key());if(info[1]!=v)throw new InvalidDataException();Match(path,info);
 }catch(Exception){
 if(a[1]==v||!Exclusive(delegate{Rollback(a);}))throw;
 if(a[1]!=a[2]){
 var prev=Verify(File.ReadAllText(Slot(a[1])+@"\manifest.txt"),Key());
 if(prev[1]!=a[1])throw new InvalidDataException();
 Match(ProgramPath(a[1]),prev);
 }
 Process.Start(new ProcessStartInfo(ProgramPath(a[1])){UseShellExecute=false});return true;
 }
 }
 if(v!=build){Process.Start(new ProcessStartInfo(path){UseShellExecute=false});return true;}
 root=Runtime(v,a[2]);return false;
 }
}
