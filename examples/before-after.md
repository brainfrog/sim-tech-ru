# Before / After Examples

## Part 1 — Examples from ГОСТ Р 58049-2017

These are the standard's own before/after pairs from section 8.2, shortened where marked «…». The last column shows what `scripts/utr-lint.py` reports on the source text. The ГОСТ rewrites are not always clean by the standard's own rules: the notes say where.

| Clause | Before (source) | After (ГОСТ rewrite) | Linter on the source |
|---|---|---|---|
| 8.2.3.4 direct order | «Работа выполняется пользователем в соответствии с …» | «Пользователь выполняет работу в соответствии с …» | `passive-voice` |
| 8.2.3.10 verbs | «Для оформления протокола по результатам осуществляют периодический контроль параметров ТО» | «Выполняют периодический контроль параметров ТО. Оформляют протокол по результатам» | `nominalization`, `undefined-abbreviation` |
| 8.2.3.11 participles | «Опознавательные знаки, расположенные на самолете, подразделяются на основной и дополнительные» | «Опознавательные знаки на самолете подразделяются на основной и дополнительные» | `participle`, `passive-voice` |
| 8.2.3.11 participles | «Переводчик, выполнивший перевод нормативного документа, по выданным замечаниям осуществляет корректировку перевода» | «Переводчик по выданным замечаниям осуществляет корректировку перевода нормативного документа» | `participle`, `nominalization` |
| 8.2.3.13 passive | «Рукава, поставляющиеся партиями, считаются одной группы, …, оформленные одним документом о качестве» | «Рукава поставляют партиями. Партией считают рукава одной группы, … и оформляют одним документом о качестве» | `participle` ×2, `passive-voice` |
| 8.2.3.14 simple sentences | «… необходимо определить диаметр специальной клипсы, которая выбирается, учитывая размер самой трубы» | «… определяют диаметр специальной клипсы с учетом размера самой трубы» | `passive-voice`, `gerund` |
| 8.2.5.3 imperative | «После приземления и остановки самолета, находящегося в аварийном состоянии, необходимо выполнять команды командира экипажа» | «После аварийного приземления и остановки самолета выполняйте команды командира экипажа» | `participle` |
| 8.2.5.4 specific | «Неисправную батарею, подготовленную к ремонту, необходимо поставить на верстак» | «Подготовленную к ремонту батарею ставят на верстак» | `participle` |
| 8.2.6.1 descriptions | «Обратите внимание, что аккумуляторные батареи 15-СЦС-45 необходимо выпускать в сухом состоянии (не запитые электролитом)» | «Внимание! Аккумуляторные батареи 15-СЦС-45 выпускаются в сухом состоянии (без электролита)» | `filler-phrase` |
| 8.2.7 warnings | «Существуют общие правила перевозки ручной клади в самолете, а некоторые авиакомпании …» (39 words) | «Пассажиру запрещено перевозить в качестве багажа: предметы, которые …» | `long-sentence` |

Where the ГОСТ rewrite itself still breaks a rule:

- 8.2.3.10 and 8.2.3.11 keep «Выполняют периодический контроль» and «осуществляет корректировку». The linter flags both. A full УТР rewrite uses the verb: «Периодически контролируют параметры ТО», «Переводчик корректирует перевод».
- 8.2.3.8 shortens a 35-word sentence to 30 words with abbreviations. The sentence is still over the 20-word cap. The example demonstrates abbreviation only.
- 8.2.5.4 rewrites with «ставят» (indefinite-personal), although 8.2.5.3 requires the plural imperative. For an instruction to the reader, write «Поставьте батарею на верстак».

## Part 2 — Applied to Agent Output

These are original examples for this skill's use case: Russian text that another agent, a translation layer, or a non-native reader parses without a human to ask. Word counts follow the ГОСТ rules in 8.2.5.1, as `scripts/utr-lint.py` counts them.

### Example A — Tool description

**Before:**
> Данный инструмент осуществляет синхронизацию состояния между сконфигурированными бэкендами, и в случае обнаружения конфликта он может разрешить его автоматически в зависимости от заданной стратегии, либо, в противном случае, вынесет конфликт на ручное рассмотрение.

**Violations flagged:**
- 32 words, over the 20-word cap.
- Nominalization: «осуществляет синхронизацию», «в случае обнаружения».
- «он может разрешить его»: «инструмент» and «конфликт» are both masculine, so «он» and «его» fit either noun.
- Three actions in one sentence: synchronize, resolve, hand over.
- «сконфигурированными»: a Russian equivalent exists («настроенными», 8.2.3.6).

Not flagged: «может разрешить». This is a hedge. The tool is not promised to succeed, and the rewrite must not promise it either.

**After:**
> Инструмент синхронизирует состояние между настроенными бэкендами. Если инструмент находит конфликт, инструмент читает заданную стратегию. Если стратегия допускает автоматическое разрешение, инструмент может разрешить конфликт автоматически. Если инструмент не разрешил конфликт, инструмент передаёт конфликт на ручное рассмотрение.

The rewrite repeats «инструмент» instead of «он». It reads heavier, but no pronoun is left to resolve. It also separates two meanings of «разрешать»: «допускает» for permission, «разрешить» only for resolving a conflict. «бэкенд» stays as a domain term: give it a glossary line if the reader may not know it.

### Example B — Error message

**Before:**
> Возможно, при обработке вашего запроса произошла ошибка, обусловленная вероятным несоответствием ожидаемому формату данных, что может быть вызвано устаревшей версией клиента.

**Violations flagged:**
- One sentence carries three claims: an error, a format mismatch, a client version.
- Participial phrase «, обусловленная …» (8.2.3.11).
- Passive «может быть вызвано» with the actor at the end (8.2.3.4, 8.2.3.13).

Not flagged: «Возможно», «вероятным», «может». The message comes from a system that does not know what went wrong. All three hedges report that accurately.

**After:**
> Возможно, ваш запрос завершился ошибкой. Вероятная причина: формат данных не совпадает с ожидаемым форматом. Устаревшая версия клиента может вызвать такое несовпадение.

**This example is the reason the modality rule exists.** Two tempting rewrites are wrong. «Запрос завершился ошибкой» asserts a failure the system only suspects. «Чаще всего причина — устаревший клиент» invents a frequency that the input does not state.

A third trap is specific to Russian. A draft of this rewrite said «не совпадает с форматом, который ожидает сервер». «формат» and «сервер» are both inanimate masculine nouns, so «который ожидает сервер» reads two ways: the format expects the server, or the server expects the format. The draft also added an actor, the server, that the source does not name. «с ожидаемым форматом» removes both problems.

### Example C — Inter-agent instruction

**Before:**
> После того как вышестоящая задача завершится и при условии отсутствия ошибок, нижестоящему агенту следует приступить к обработке выходного артефакта, однако стоит учитывать, что в условиях тайм-аута иногда формируются неполные артефакты.

**Violations flagged:**
- 30 words, over the 20-word cap.
- Nominal constructions: «при условии отсутствия ошибок», «приступить к обработке», «в условиях тайм-аута».
- One sentence, three facts: the completion condition, the next action, an edge-case warning.
- The warning comes last, after the action it applies to (8.2.7).

**After:**
> Дождитесь, когда вышестоящая задача завершится без ошибок. Внимание: при тайм-ауте иногда формируется неполный артефакт. Убедитесь, что выходной артефакт полный. Затем обработайте выходной артефакт.

Three deliberate calls, stated here rather than hidden:
- «следует приступить к обработке» became the imperative «обработайте». By ГОСТ section 6, «следует» is a recommendation, so this raises its strength. The change is defensible only because the text is a procedure for the executing agent and the step is not optional. If the step is optional, write «Затем рекомендуется обработать выходной артефакт».
- The passive «формируется» stays. The source does not say what produces the partial artifact, and the rewrite must not invent an actor. «иногда» stays too.
- «Убедитесь, что выходной артефакт полный» is **new**. The source warns about partial artifacts but does not say what to do. Adding the check makes the warning actionable, but it is added content. If the source's silence was deliberate, drop the sentence.

### Example D — README prose (УТР-flavored mode)

**Before:**
> Наш слой кэширования бесшовно встраивается в ваш существующий стек с минимальными трудозатратами и без привязки к вендору; он использует семантическое сходство, что позволяет кардинально сократить количество промахов кэша, традиционно являющихся бичом нагрузок на LLM.

**Violations flagged:**
- Marketing claims with no measurement: «бесшовно», «с минимальными трудозатратами», «кардинально».
- Semicolon joining two ideas.
- «он»: «слой» and «стек» are both masculine.
- Metaphor «бичом» (8.2.3.5) and participial phrase «являющихся» (8.2.3.11).
- «вендору»: a Russian equivalent exists («поставщику»).
- 34 words, over even the 25-word soft cap.

**After:**
> Слой кэширования встраивается в ваш текущий стек и не привязывает вас к одному поставщику. Слой сравнивает запросы по смысловому сходству. Это сокращает число промахов кэша. Промахи кэша — частая проблема нагрузок на LLM.

УТР-flavored mode kept the explanatory order and did not force a fixed term for every concept. It still cut the marketing claims, the semicolon, the metaphor, and the length. «с минимальными трудозатратами» and «кардинально» are gone because nothing in the source measures them. If the author has the number («подключение — две строки конфигурации», «промахов на 40% меньше»), put the number back.

### Example E — Ambiguous reference

**Before:**
> Модуль вызывает сервис, который возвращает ответ, и если он не пришёл, его нужно перезапустить.

The linter reports nothing here. This is Scan Checklist item 7, and it needs reading:
- «который» fits «модуль» and «сервис». Russian attaches it to the nearest noun, so the rewrite keeps «сервис».
- «он не пришёл» fits only «ответ»: a module or a service does not «arrive».
- «его нужно перезапустить» fits «модуль» and «сервис». Nothing in the source decides between them.

**After:**
> Модуль вызывает сервис. Сервис возвращает ответ. Если ответ не пришёл, перезапустите [модуль или сервис].
>
> Неоднозначно в источнике: «его нужно перезапустить» — перезапустить модуль или сервис.

The rewrite does not pick a reading. With a human present, ask. Without one, the bracket and the report line make the gap visible to the next reader. «нужно» is a requirement, so the imperative «перезапустите» keeps its strength.

### Example F — Modality in an instruction

**Before:**
> В случае возникновения ошибки следует повторить запрос, при этом необходимо убедиться, что срок действия токена не истёк.

**Violations flagged:**
- Two commands in one sentence (8.2.5.2).
- Nominal construction «в случае возникновения ошибки».

**After:**
> Если возникнет ошибка, следует повторить запрос. При повторе убедитесь, что срок действия токена не истёк.

The two modal words get different treatment because ГОСТ section 6 gives them different strength. «необходимо убедиться» is a requirement and becomes the imperative «убедитесь». «следует повторить» is a recommendation and stays one. «Если возникнет ошибка, повторите запрос» reads better, but it turns a recommendation into a command.

The tense stays general: «в случае возникновения» becomes «если возникнет», not «если возникла». «при этом» becomes «при повторе», not «перед повтором»: the source does not say that the check comes first.

## How to Read These Examples

Part 1 shows the rules of the standard itself. Part 2 shows the transfer to agent text. The same discipline — active voice, direct word order, one command per sentence, verbs instead of nouns, explicit conditions, a noun instead of an ambiguous pronoun — makes Russian text safer to parse for a machine reader, not only for an aircraft technician.
