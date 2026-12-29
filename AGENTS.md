# Работа с AutoCAD MCP Manager V6

Читайте [маршруты пользователя](docs/roof6.md), [проверки](docs/build6.md) и [карту](graphs/README.md). Начните с git status и git log. Версии 4 и 5 сохранены отдельно. Не обновляйте их при сборке V6.

## Как проследить запрос

| Задача | Откуда начать | Проверка |
|---|---|---|
| Окно и обновление | src/ui.xaml → App.cs → manager.py | test_migration.ps1, testconfig.py |
| Отдельное подключение приложения | integrations.probe → roof.status → manager.available_backend | test_matrix.py, test_optional.py |
| Запрос по-русски | skills_host.route → engineering_ru.register → nano24.register | test_catalog.py, test_workflow.py |
| Передача DWG | roof.cad_session → handoff → cad_context | test_roof.py |
| Эскиз и запись | nano24.inspect → review24.issue → confirm → office_ru.save_snapshot → nano24.draw | test_nano24.py, test_review24.py |
| Кровля | roof.prepare → review24.review → lira_bridge.build или calculate → direct_results | test_lira.py, test_workflow.py |
| AutoCAD 3D | native_bridge.py → native/Native.cs | test_preview.py и проверка на копии DWG |

## Как менять

1. В src используйте graphify update . и graphify query "имя функции" --budget 500. Сверяйте результат с исходником. В репозитории сохраняется одна проверенная на локальные данные карта graphs/manager6.html.
2. Для новой команды проверьте READ и WRITE, регистрацию инструмента, русское описание, маршрут и прежний набор DISCOVERY_PINNED при миграции. Режим чтения не должен разрешать изменения.
3. Для нового модуля обновите build.ps1 и Sync в App.cs. Перед изменением встроенных файлов сохраните SHA256 опубликованных экземпляров в Previous. Не разрешайте заменять произвольные локальные файлы.
4. Тестируйте в отдельном runtime и на копиях. Отдельно указывайте имитации COM, проверку протокола MCP и проверку приложений. Не подменяйте успешный расчёт подтверждением запуска.
5. Перед публикацией проверьте обновление с предыдущего EXE, самодиагностику, SHA256, ссылки, карту и документацию. Для 6.0.N следуйте docs/build6.md. Проверьте Updates.cs, UpdateMenu.cs, skills_host.py и test_updates.ps1. Публикуйте подписанный манифест и EXE вместе через GitHub Releases. Код идёт в main, единственный EXE в download-v6. Не сливайте эти ветки. Не публикуйте рабочие чертежи, локальные журналы и ключи.
