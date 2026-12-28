# Карты Graphify

Нажмите на файл, выберите **Download raw file** и откройте его в браузере. Для библиотеки vis-network нужен доступ к unpkg.com. Увеличивайте масштаб колёсиком и выбирайте узлы. Карты показывают группы и связи в коде. Они не подтверждают работоспособность команд.

* [Исходники Version 6](manager6.html) — 499 узлов и 1 227 связей. Для обмена найдите cad_transfer, handoff, prepare, read_context и overlay в engineering_ru.py и roof.py. Найдите register в engineering_ru.py и проследите цепочки до budget, item, workbook, _save_cached, views, native_mesh, stl_mesh и checked_mesh. Обновление выполняется командой graphify update . из src. Проверьте src/graphify-out/graph.html на локальные данные перед копированием в graphs/manager6.html.
* [Пять проектов](repositories.html) — Graphify обработал 1 313 файлов. Граф содержит 27 534 узла и 80 063 связи. HTML свёрнут до 751 сообщества. Часть связей выведена автоматически.
* [AutoCAD 2021](autocad2021.html) — 5 888 узлов по индексу публичных сигнатур Interop.Common. В карту не входят внутренний код Autodesk или пользовательские DWG.

## Что использовано

| Источник | Роль |
|---|---|
| [U-C4N](https://github.com/U-C4N/Autocad-MCP/tree/1a8c3415a83bfdbfd491211fb30ffc43b16c291e) | Базовый Python MCP и рекомендации по проверке |
| [santmun](https://github.com/santmun/autocad-claude-skills/tree/51516751dbecd3299186161eb1b902ee3b1d21c4) | Пять генераторов и примеры JSON |
| [ed-fos](https://github.com/ed-fos/autocad-mcp/tree/d9be56aba52fa7ccf5cec5ac716fc31ca4c60c9c) | Два справочных навыка Architecture. Специализированные команды версии 2027 недоступны в обычном AutoCAD 2021 |
| [debug23win](https://github.com/debug23win/autocad-mcp) | Пакетные операции и проверка геометрии, адаптированные в Version 5 |
| [nomhuynh](https://github.com/nomhuynh/autocad-mcp) | Сравнение архитектуры. Код без явной лицензии не включён |

Исходные инструкции в cad_skills.zip доступны по запросу. Менеджер добавляет русские пояснения и маршрутизацию. Базовые лицензии находятся в licenses и в архивах компонентов.
