<picture><source media="(prefers-color-scheme: dark)" srcset="src/assets/autocad-dark.svg"><img src="src/assets/autocad-light.svg" width="100%" alt="AutoCAD MCP Manager"></picture>

**Windows x64 · Claude Desktop · AutoCAD · nanoCAD 24 · ЛИРА-САПР 2024**

[Что добавлено](docs/engineering6.md) · [Пример Excel](docs/examples/sample.xlsx) · [Пример DXF](docs/examples/views.dxf) · [Карта кода](graphs/manager6.html)

## Version 6

**[nanoCAD 24 и ЛИРА-САПР 2024](docs/roof6.md)** · Чтение объектов и слоёв, проверка осей, предварительная проверка и пакетное построение в nanoCAD. Для кровли можно подготовить черновик стержневой схемы, запустить расчёт копии готовой модели LIR и запросить результаты. Интеграция экспериментальная. Приложения выбираются независимо.

**Обновление.** Суммы в Excel видны сразу. Blender автоматически отодвигает камеру, если модель выходит за кадр. Добавлены виды из STL и экспериментальный путь для сложных тел DWG в AutoCAD 2021. Расширены проверки русских запросов и совместимости установщика.

**При переходе со старой V6** сохраните DWG, закройте AutoCAD и выйдите из Claude через трей. Запустите обновлённый EXE, нажмите «Проверить», затем откройте оба приложения и повторите проверку. [Подробнее](docs/version6.md) · [Что проверено](docs/build6.md)

Расчёт материалов, Excel с проверкой цен, обмер и аудит DWG, фасады и сечения, библиотека блоков, профили бюро и восстановление копий. [20 карточек стандартов](docs/standards.md). Работа с AutoCAD не требует Blender или Revit.

<a href="https://github.com/antonshkelll/autocad-mcp-manager/blob/0381c1494f2ccbdf2d70c89d1468522b50097b1a/AutoCAD-MCP-Manager-V6.exe?raw=true"><img src="src/assets/download6.svg" width="245" alt="Скачать EXE · V6 ↓"></a> <a href="docs/version6.md"><img src="src/assets/guide6.svg" width="245" alt="Инструкция · V6 →"></a>

## Version 5

Проверка DWG и слоёв, нативные размеры и штриховка, архитектурные инструменты, проверка геометрии и оформление листов.

<a href="https://github.com/antonshkelll/autocad-mcp-manager/releases/download/version-5/AutoCAD-MCP-Manager-V5.exe"><img src="src/assets/download5.svg" width="245" alt="Скачать EXE · V5 ↓"></a> <a href="docs/version5.md"><img src="src/assets/guide5.svg" width="245" alt="Инструкция · V5 →"></a>

## Version 4

Базовое подключение AutoCAD, СПДС и 3D. Для AutoCAD 2021 предусмотрены LOFT, SWEEP, скругление и фаска рёбер.

<a href="https://github.com/antonshkelll/autocad-mcp-manager/releases/download/version-4/AutoCAD-MCP-Manager.exe"><img src="src/assets/download4.svg" width="245" alt="Скачать EXE · V4 ↓"></a> <a href="docs/version4.md"><img src="src/assets/guide4.svg" width="245" alt="Инструкция · V4 →"></a>

## Как связаны программы

```mermaid
flowchart TD
    C[Claude Desktop] --> M[AutoCAD MCP Manager V6]
    M --> A[AutoCAD]
    M --> N[nanoCAD 24]
    M --> L[ЛИРА-САПР 2024]
    A <-->|Копия DWG| N
    N -->|Оси LINE| P[Проверка и эскиз]
    A -->|Оси DXF| P
    P -->|После согласования| L
    L -->|Выгрузка и сверка| R[Отдельный DXF результатов]
    M -.-> O[Revit · Blender · IFC]
```

[История изменений](https://github.com/antonshkelll/autocad-mcp-manager/commits/main/) · [Тесты и сборка](docs/build6.md)

## Карта Graphify

[Карта V6](graphs/manager6.html) · [Навигация по коду для ИИ и разработчиков](AGENTS.md) · [Источники](graphs/README.md)

На странице файла нажмите **Download raw file** и откройте HTML в браузере с интернетом.

**Автор и сопровождение** — [@antonshkelll](https://github.com/antonshkelll). [Код и тесты](src/) · [Документация](docs/) · [Лицензии](src/licenses/)

## Окно Version 6

![Проверка доступных программ](src/assets/preview6.png)

[Сборка и результаты проверок](docs/build6.md) · [Исходная документация Version 5](docs/development.md)

Независимый проект. AutoCAD, Claude Desktop, Blender и Revit устанавливаются отдельно. EXE без цифровой подписи.
