# Компоненты и сборка

Для сборки требуются библиотеки из установленного AutoCAD 2021 x64 в Program Files/Autodesk/AutoCAD 2021. build.ps1 вызывает native/build.ps1. В EXE входят CadMcp5.dll, PackageContents.xml и native_bridge.py. Для проверки геометрии соберите Tests.dll через native/test.ps1. Если консоль не разрешает загрузку, проверьте код, загрузите Tests.dll через NETLOAD в отдельной тестовой сессии и выполните MCP5VERIFY. Результат записывается в native/test.log.

## Что входит в репозиторий

| Файл | Назначение |
|---|---|
| App.cs, ui.xaml | Окно WPF, выбор профиля Claude, распаковка, контроль целостности и запуск проверок |
| manager.py | Загрузка Python-пакетов, тесты, запись настроек и создание отчёта |
| bridge.py | Точка входа инженерного сервера. Фиксирует запрос каталога инструментов от клиента Claude |
| payload.zip | Готовая среда Python, исходники двух серверов, bridge.py, лицензии и список загрузок lock.json |
| dependencies.json | Копия списка URL и SHA-256 для проверки поставки |
| hashes.txt | SHA-256 выбранных исполняемых файлов библиотек после распаковки |
| build.ps1, preview.ps1 | Сборка EXE и создание снимка интерфейса |
| testconfig.py | Тесты конфигурации с временной папкой |

В комплект входят [Python 3.12.10 для Windows x64](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip), [U-C4N 1.9.0](https://github.com/U-C4N/Autocad-MCP/tree/1a8c3415a83bfdbfd491211fb30ffc43b16c291e) и [C48H74 0.3.1](https://github.com/C48H74/autocad-mcp/tree/b296bf0508bbbe9d244b821624a97a6b6d2ca5d9). Условия распространения сторонних компонентов находятся в [licenses](../src/licenses). Прямой вызов AutoLISP и произвольных команд отключён. Связь MCP работает через стандартные потоки процесса.

## Сборка из корня проекта

Нужны Windows x64, Windows PowerShell или PowerShell 7 и .NET Framework 4.8 с компилятором C#. Для запуска тестов исходного кода нужен Python 3.12. Для сборки EXE используется готовый payload.zip.

```powershell
.\build.ps1
Get-FileHash .\AutoCAD-MCP-Manager-V5.exe -Algorithm SHA256
python -X utf8 testconfig.py
```

Если изменили bridge.py, cad_3d.py или dependencies.json, перед сборкой обновите их копии в архиве командой `python refresh_payload.py`. При замене библиотек нужно пересобрать hashes.txt по проверенной чистой установке. Сборка из исходников не гарантирует совпадения хеша EXE с опубликованным релизом.

## Как проверить релиз

```powershell
$p = Start-Process .\AutoCAD-MCP-Manager-V5.exe -ArgumentList '--selftest' -PassThru -Wait -WindowStyle Hidden
$p.ExitCode
```

Код 0 означает успешную самопроверку. Лог в последнем каталоге `%TEMP%\CAD-Test-*` должен заканчиваться строкой `SELFTEST OK`. Тест скачивает зависимости, работает во временном профиле, проверяет DXF и PDF, добавляет и убирает MCP. Временная папка остаётся для диагностики.

Проверка с реальным AutoCAD выполняется отдельно по [инструкции](version5.md). Локальный тест не доказывает, что сработает конкретный запрос к модели. Для проверки хеша скачанного EXE сравните результат Get-FileHash с SHA256SUMS.txt на странице релиза.


## Version 5

Модуль cad_3d.py добавляет 3D-полилинию и четыре разновидности тел. В режиме COM с редактированием ENABLE_3D включён. Для DXF и режима чтения он выключен. refresh_payload.py обновляет поиск в pro/discovery/transform.py внутри архива. Кириллица учитывается при разборе запроса, закреплённые инструменты возвращаются в поиск после фильтрации прав. Русские синонимы находятся в bridge.py. [Каталог](tools.md) · [Результаты испытаний](tests.md)
