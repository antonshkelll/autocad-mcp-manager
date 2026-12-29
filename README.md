<picture><source media="(prefers-color-scheme: dark)" srcset="src/assets/autocad-dark.svg"><img src="src/assets/autocad-light.svg" width="100%" alt="AutoCAD MCP Manager"></picture>

# AutoCAD MCP Manager

**Version 6 · Windows x64 · Claude Desktop · на русском языке**

Работайте с чертежами и расчётными моделями через чат. Откройте только нужные программы. Менеджер проверит каждую отдельно и покажет, где уже можно работать.

<a href="https://github.com/antonshkelll/autocad-mcp-manager/releases/latest/download/AutoCAD-MCP-Manager-V6.exe"><img src="src/assets/download6.svg" width="245" alt="Скачать EXE · V6 ↓"></a> <a href="docs/version6.md"><img src="src/assets/guide6.svg" width="245" alt="Подробная инструкция"></a>

[Что изменилось в 6.0.2](https://github.com/antonshkelll/autocad-mcp-manager/releases/tag/v6.0.2) · [Как вернуться к прежней сборке](docs/updates.md) · [Архив версий](#архив-версий)

## Первый запуск

1. **Скачайте один EXE.** Запустите его и нажмите **Проверить**. Для установки нужен интернет. Python и Git устанавливать не нужно.
2. **Перезапустите Claude Desktop** по подсказке менеджера. Для полного выхода используйте значок в трее Windows.
3. **Откройте копию проекта** в нужной программе и снова нажмите **Проверить**. Зелёная карточка означает, что модуль ответил. Ненужные приложения можно оставить закрытыми.

> Уже используете V6 без автообновления? Сохраните работу, закройте AutoCAD и полностью выйдите из Claude. Запустите новый EXE один раз и нажмите «Проверить». Удалять прежнюю V6 не нужно.

## Что написать Клоду

| Задача | Пример сообщения |
|---|---|
| Проверить связь | «Какие программы доступны? Покажи активный чертёж и первые пять слоёв. Ничего не меняй» |
| Передать DWG | «Открой копию сохранённого чертежа из Автокада в Нанокаде и сверь имя файла» |
| Подготовить расчёт | «Проверь оси кровли в Нанокаде и покажи эскиз для ЛИРЫ. Дождись моего согласия» |

Обмен между приложениями выполняется по запросу. Сохранённый DWG передаётся копией. Для ЛИРА-САПР используются оси и отдельная расчётная модель. После изменения исходника создайте новую передачу. Перед расчётом инженер проверяет сечения, опоры, связи и нагрузки.

**Первый запуск — в режиме чтения.** Для изменений нажмите **Разрешить редактирование**, подтвердите выбор и полностью перезапустите Claude через трей. Работайте с копиями.

<img src="src/assets/preview6.png" alt="Окно проверки доступных программ" width="460">

## Как приходят обновления

Начиная с 6.0.1 менеджер и подключение Claude проверяют GitHub Releases при запуске, не чаще раза в шесть часов. Новая сборка готовится отдельно. Открытый сеанс продолжает работу. Чтобы перейти на обновление, перезапустите Claude и менеджер. Без интернета можно использовать уже установленную версию.

В меню **•••** доступны проверка обновлений, отключение автоматики, журнал и возврат к предыдущей сборке. [Подробнее об обновлениях и восстановлении](docs/updates.md)

## Руководства

[AutoCAD и быстрый старт](docs/version6.md) · [nanoCAD 24 и ЛИРА-САПР 2024](docs/roof6.md) · [Обмеры, сметы и оформление](docs/engineering6.md) · [Стандарты](docs/standards.md)

AutoCAD, nanoCAD, ЛИРА-САПР, Revit и Blender устанавливаются отдельно. IFC входит в комплект. Интеграции для инженерных расчётов экспериментальные. Подпись пакета обновления не заменяет подпись Windows Authenticode.

## Как связаны программы

**Каждая программа работает отдельно.** Для черчения в AutoCAD или nanoCAD не требуется запускать ЛИРУ. Пунктиром показаны дополнительные возможности. Передача модели и запуск расчёта требуют отдельного запроса.

```mermaid
flowchart TD
    C[Claude Desktop] --> M[AutoCAD MCP Manager V6]
    M --> A[AutoCAD]
    M --> N[nanoCAD 24]
    M --> L[ЛИРА-САПР 2024]
    A <-.->|Копия DWG по запросу| N
    N -.->|Оси LINE| P[Проверка и эскиз]
    A -.->|Оси DXF| P
    P -.->|После согласования| L
    L -.->|Выгрузка и сверка| R[Отдельный DXF результатов]
    M -.-> O[Revit · Blender · IFC]
```

[История изменений](https://github.com/antonshkelll/autocad-mcp-manager/commits/main/) · [Тесты и сборка](docs/build6.md)

## Карта Graphify

[Карта V6](graphs/manager6.html) · [Навигация по коду для ИИ и разработчиков](AGENTS.md) · [Источники](graphs/README.md)

На странице файла нажмите **Download raw file** и откройте HTML в браузере с интернетом.

**Автор и сопровождение** — [@antonshkelll](https://github.com/antonshkelll). [Код и тесты](src/) · [Документация](docs/) · [Лицензии](src/licenses/)

## Архив версий

[Version 6 до автообновления · EXE](https://github.com/antonshkelll/autocad-mcp-manager/blob/0381c1494f2ccbdf2d70c89d1468522b50097b1a/AutoCAD-MCP-Manager-V6.exe?raw=true) · [Все выпуски](https://github.com/antonshkelll/autocad-mcp-manager/releases)

### Version 5

Проверка DWG и слоёв, нативные размеры и штриховка, архитектурные инструменты, проверка геометрии и оформление листов.

<a href="https://github.com/antonshkelll/autocad-mcp-manager/releases/download/version-5/AutoCAD-MCP-Manager-V5.exe"><img src="src/assets/download5.svg" width="245" alt="Скачать EXE · V5 ↓"></a> <a href="docs/version5.md"><img src="src/assets/guide5.svg" width="245" alt="Инструкция · V5 →"></a>

### Version 4

Базовое подключение AutoCAD, СПДС и 3D. Для AutoCAD 2021 предусмотрены LOFT, SWEEP, скругление и фаска рёбер.

<a href="https://github.com/antonshkelll/autocad-mcp-manager/releases/download/version-4/AutoCAD-MCP-Manager.exe"><img src="src/assets/download4.svg" width="245" alt="Скачать EXE · V4 ↓"></a> <a href="docs/version4.md"><img src="src/assets/guide4.svg" width="245" alt="Инструкция · V4 →"></a>
