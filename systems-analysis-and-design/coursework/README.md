# Спецификация требований к агрегатору шавермы

Комплект итераций 1–5 включает спецификацию, модели процессов и архитектуры и презентацию защиты.

## Что открыть

- [requirements_specification.docx](requirements_specification.docx) — основной редактируемый отчёт для сдачи.
- [requirements_specification.pdf](requirements_specification.pdf) — версия для просмотра с оглавлением и закладками.
- [defense_presentation.pptx](defense_presentation.pptx) — десять слайдов с заметками докладчика на 6 минут 55 секунд.
- [defense_presentation.pdf](defense_presentation.pdf) — версия презентации для просмотра.
- [diagrams_sources.zip](diagrams_sources.zip) — редактируемые диаграммы и неизменённый пользовательский BPMN-исходник.

PDF экспортирован из редактируемого Word. Оглавление показывает номера страниц разделов и подразделов. Крупные диаграммы размещены на листах A3, остальные страницы используют A4.

## По этапам

| Этап | Содержание | Текст |
| --- | --- | --- |
| 1 | Карта 19 стейкхолдеров, план выявления, три SMART-цели с ценностью для оператора бизнеса | [01_iteration_1.md](01_iteration_1.md) |
| 2 | Два процесса TO-BE: поиск и выбор; публикация и модерация отзыва | [02_iteration_2.md](02_iteration_2.md) |
| 3 | 16 табличных спецификаций UC с 199 строками действий и 204 FR с приёмочными примерами | [03_iteration_3.md](03_iteration_3.md) |
| 4 | C1, C2, C3, семь классов и последовательность модерации UC-04 | [04_iteration_4.md](04_iteration_4.md) |
| 5 | 31 измеримое NFR для общей системы, веба и десктопа | [05_iteration_5.md](05_iteration_5.md) |

Дополнительно: [видение и правила](00_introduction.md), [чек-лист и глоссарий](06_appendix.md), [полный текст Markdown](requirements_specification.md).

## Диаграммы

- BPMN поиска: [Draw.io](diagrams/02_search_process.drawio), [BPMN 2.0 XML](diagrams/02_search_process.bpmn), [PDF](diagrams/02_search_process.pdf), [PNG](diagrams/02_search_process.png).
- BPMN публикации и модерации: [Draw.io](diagrams/02_review_process.drawio), [BPMN 2.0 XML](diagrams/02_review_process.bpmn), [PDF](diagrams/02_review_process.pdf), [PNG](diagrams/02_review_process.png).
- Use Case: [Draw.io](diagrams/03_use_cases.drawio), [PlantUML](diagrams/03_use_cases.puml), [PDF](diagrams/03_use_cases.pdf), [PNG](diagrams/03_use_cases.png).
- Вход и выход всех пользовательских ролей: [Draw.io](diagrams/03_authentication.drawio), [PlantUML](diagrams/03_authentication.puml), [PDF](diagrams/03_authentication.pdf), [PNG](diagrams/03_authentication.png).
- C1 — [PlantUML](diagrams/04_c1_context.puml) и [PDF](diagrams/04_c1_context.pdf).
- C2 — [PlantUML](diagrams/04_c2_containers.puml) и [PDF](diagrams/04_c2_containers.pdf).
- C3 — [PlantUML](diagrams/04_c3_api_components.puml) и [PDF](diagrams/04_c3_api_components.pdf).
- Классы — [PlantUML](diagrams/04_uml_classes.puml) и [PDF](diagrams/04_uml_classes.pdf).
- Последовательность модерации — [PlantUML](diagrams/04_uml_moderation_sequence.puml) и [PDF](diagrams/04_uml_moderation_sequence.pdf).

Файлы .drawio открываются в diagrams.net, .bpmn — в редакторе BPMN, .puml — в PlantUML. В каждом сквозном BPMN процессе роли разделены дорожками; карты вынесены в закрытый пул. Развилки и слияния разделены, у каждого процесса одно начало и одно завершение. Технические ошибки описаны в UC и NFR. Выбор источников оценок и поставщика карт пока открыт.

## Обновление исходников

Из корня D:\sad в PowerShell:

```powershell
uv venv .venv
uv pip install --python .venv\Scripts\python.exe -r tools\requirements.txt
.venv\Scripts\python.exe -X utf8 tools\build_diagrams.py --bpmn-only
.venv\Scripts\python.exe -X utf8 tools\build_diagrams.py --use-cases-only
.venv\Scripts\python.exe -X utf8 tools\build_architecture.py .venv\plantuml-1.2025.10.jar
.venv\Scripts\python.exe -X utf8 tools\build_report.py
.venv\Scripts\python.exe -X utf8 tools\validate_deliverables.py
```

Отчёт редактируется в Word. Сценарии и FR хранятся в `tools/revision_content.py`, `tools/supplemental_cases.py` и `tools/atomic_requirements.py`. Перенос их изменений в Word выполняет `tools/update_use_case_report.py`. После предварительного экспорта Word в PDF передайте этот PDF через `--pages-from`, чтобы сохранить номера страниц оглавления, затем экспортируйте итоговый PDF. Для проверки комплекта обновите файлы внутри `shawarma_coursework.zip`.

Сборка визуализаций использует Arial из `C:\Windows\Fonts`. Для `build_architecture.py` нужны Java и локальный [PlantUML 1.2025.10](https://repo.maven.apache.org/maven2/net/sourceforge/plantuml/plantuml/1.2025.10/plantuml-1.2025.10.jar). Исходники архитектуры лежат в `diagrams/04_*.puml`, описания итераций в `sources/`, модели процессов в `tools/revision_diagrams.py`. Результаты проверки доступны в [validation.json](validation.json).
