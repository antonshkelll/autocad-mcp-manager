# AutoCAD MCP Manager · Version 5 Preview

[**Скачать Version 5 для теста**](https://github.com/antonshkelll/autocad-mcp-manager/releases/download/version-5/AutoCAD-MCP-Manager-V5.exe) · [**Инструкция Version 5**](docs/version5.md)

Проверка Quick, русские подсказки, проекции до записи, контроль габаритов и пересечений, заготовки окна, двери, лестницы и листа СПДС. Тестируйте на копии DWG в AutoCAD 2021 x64.

## Стабильная Version 4

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/autocad-dark.svg"><img src="assets/autocad-light.svg" width="100%" alt="AutoCAD MCP Manager"></picture>

<p align="center">
  <a href="https://github.com/antonshkelll/autocad-mcp-manager/releases/download/version-4/AutoCAD-MCP-Manager.exe?build=b84fe59"><img src="assets/download.svg" width="265" alt="Скачать установщик"></a>
  &nbsp;
  <a href="docs/guide.md"><img src="assets/guide.svg" width="316" alt="Инструкция для заказчика"></a>
</p>

**Version 4** · Windows x64 · [Страница релиза и контрольная сумма](https://github.com/antonshkelll/autocad-mcp-manager/releases/latest)

**AutoCAD 2021 x64** · [LOFT, SWEEP, скругление и фаска рёбер](docs/guide.md#native). Расширение входит в EXE. После обновления перезапустите AutoCAD и Claude.

Менеджер подключает Claude Desktop к AutoCAD на одном компьютере. Первую проверку можно провести без AutoCAD на тестовом чертеже. Отдельно устанавливать Python и вводить ключ API не нужно.

В EXE встроен [помощник СПДС](spds-autocad/SKILL.md). Попросите Claude вызвать `spds_autocad` перед оформлением листа.

## 3D и архитектура

Для создания объектов в открытом DWG выберите **••• → Разрешить 3D и редактирование…**. Полностью перезапустите Claude и откройте новый чат. Кнопка «Проверить» сама по себе не даёт разрешения на запись в новом подключении.

[Пример с параллелепипедом 200 × 200 × 100](docs/guide.md#3d) · [Каталог инструментов](docs/tools.md) · [Что проверено](docs/tests.md) · [Version 3](https://github.com/antonshkelll/autocad-mcp-manager/releases/tag/version-3)

## Как начать

1. Откройте Claude Desktop и копию сохранённого DWG в полной версии AutoCAD.
2. Запустите **AutoCAD-MCP-Manager.exe** и нажмите **«Проверить»**. При первом запуске нужен интернет.
3. Если менеджер попросит, полностью закройте Claude через значок в трее, откройте его и повторите проверку.

<p align="center"><img src="assets/preview.png" width="490" alt="Окно менеджера с кнопкой Проверить"></p>

В новом подключении включён режим чтения. Для проверки из чата попросите Claude вызвать `drawing_info` и назвать открытый файл. Сверьте ответ с заголовком окна AutoCAD.

## Что проверяет программа

| Шаг | Что считается успехом |
|---|---|
| Автономная проверка | U-C4N создаёт DXF и PDF. Размеры детали совпадают с заданием. C48H74 независимо считывает семь объектов. |
| Claude Desktop | Клиент, представившийся Claude, запросил каталог инструментов у работающего сервера. |
| AutoCAD | Отдельный сеанс MCP прочитал сведения об активном DWG через Windows COM. |

**Статус испытаний.** Проверены установка в чистую папку, тест DXF и работа с временной конфигурацией. Полный сценарий с настоящими Claude Desktop и AutoCAD на рабочем месте ещё требует проверки. EXE не подписан. Используйте копии чертежей.

[Подробная инструкция и решение проблем](docs/guide.md) · [Компоненты, исходники и сборка](docs/development.md)

Независимый проект. В основе лежат [U-C4N/Autocad-MCP](https://github.com/U-C4N/Autocad-MCP) и [C48H74/autocad-mcp](https://github.com/C48H74/autocad-mcp). AutoCAD и Claude Desktop устанавливаются отдельно.
