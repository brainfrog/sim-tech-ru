---
name: sim-tech-ru
description: "Use when Russian text must be parsed without a human to resolve ambiguity — tool descriptions, error messages, inter-agent instructions, system prompts, status reports — and misreading has a real cost, or when Russian text reads as dense, bureaucratic, or easy to misparse. Applies упрощённый технический русский (УТР) from ГОСТ Р 58049-2017, the Russian counterpart of ASD-STE100. Triggers: УТР, упрощённый технический русский, ГОСТ Р 58049, перепиши однозначно, убери двусмысленность, упрости для агента, контролируемый язык, simplified technical Russian, disambiguate Russian text. Not for creative or marketing copy. For human-facing prose clean-up use slop-stop."
version: 0.1.0
---

# Simplified Technical Russian (УТР, ГОСТ Р 58049-2017)

ГОСТ Р 58049-2017 is the Russian national standard for translating aviation operational documentation. Section 8.2 defines УТР (упрощённый технический русский язык), a controlled language modelled on ASD-STE100: the standard cites STE100 Issue 7 as its reference [1]. УТР removes the same two sources of misreading as STE: words with more than one meaning, and sentences with more than one possible structure.

This skill applies УТР to a different reader: an **AI agent or a downstream system** that parses a Russian string — an error message, a tool description, an inter-agent instruction, a status report — with no human in the loop to resolve ambiguity.

Russian adds traps that English does not have. Keep them in mind on every pass:

- **Nominative = accusative.** Inanimate masculine and neuter nouns have one form for subject and object. «Сервис вызывает модуль» and «Модуль вызывает сервис» differ only in word order. Free word order allows both readings. Only direct order (8.2.3.4) fixes one.
- **Agreement, not meaning, picks the antecedent.** «он», «его», «который» agree in gender and number. In «Модуль вызывает сервис, который не отвечает», «который» fits both nouns.
- **One verb, opposite readings.** «разрешить конфликт» (resolve) and «разрешить запись» (permit). «удалённый файл» (deleted or remote). «отказ» (failure or refusal).
- **Missing «ё».** «Все удалено» can read as «all of them deleted», «Всё удалено» means «everything is deleted».

## When to Use This Skill

- An agent's output (explanation, instruction, log message, tool description) in Russian reads as dense, bureaucratic (канцелярит), or ambiguous.
- Russian text will be consumed by another agent, a translation pipeline, or a non-native reader, and misparsing has a real cost.
- You are writing a Russian prompt, system message, or tool description and want to remove ambiguity before a model sees it.
- You want a **before/after** table showing which rule was violated and how the rewrite fixes it. Ask for it — the default output is the rewritten text alone (see Output Format).

This skill is not for creative or marketing copy — УТР is deliberately flat and literal. If the reader is a human and the goal is natural, non-AI-sounding prose, use slop-stop instead.

## Two Modes

Pick a mode before rewriting. If the user does not say which, infer it from the text type. Keep the choice internal unless the user asks for the rule table.

**Strict (строгий)** — procedures, error messages, tool and function descriptions, inter-agent instructions, safety text. Anywhere a wrong reading has a cost. Apply every rule below, including the 20-word cap and one-term-one-concept discipline.

**УТР-flavored (мягкий)** — READMEs, ADRs, design docs, MR descriptions, changelogs, explanatory prose. Apply the structural rules in full and treat the lexical rules as advisory. Keep active voice, direct word order, no semicolon joins, no nominalization, no marketing adjectives, no jargon. Allow a sentence cap of 25 words and some vocabulary range: a strict rewrite of prose reads as a personality transplant rather than a clarification.

## Source and Scope

This skill encodes section 8.2 of ГОСТ Р 58049-2017: 8.2.3 general writing rules, 8.2.4 technical translation, 8.2.5 instructions, 8.2.6 descriptive text, 8.2.7 warnings. It also uses the modal verb convention of section 6. `references/writing-rules.md` has the full summary with clause numbers. You never need the standard's full text or the internet.

Unlike STE100, УТР has **no fixed dictionary**. The standard instead requires a project terminology base (ТБ) and a glossary, approved before work starts (8.1.3–8.1.9). So the lexical discipline here means one term per concept inside the text, plus a glossary entry for each domain term that must stay.

Some rules below are not in ГОСТ. They are marked **(skill)** and come from STE100 or from Russian grammar. `references/writing-rules.md` states the source of each one.

## Core Rewrite Rules

The rules divide into two kinds. **Structural rules** describe sentence shape, and you can apply them from the description alone. **Lexical rules** depend on a project terminology base that you usually do not have. Apply the structural rules with confidence. Apply the lexical rules as a direction of travel, and do not imply approval of a term that you cannot verify.

### Structural rules — apply these

| Rule (ГОСТ clause) | Do | Don't |
|---|---|---|
| Active voice (8.2.3.3, 8.2.3.13) | «Агент удаляет файл.» | «Файл удаляется агентом.» «Файл был удалён агентом.» A passive or an indefinite-personal form («файл удаляют») is acceptable in a description when the actor is unknown or irrelevant. |
| Direct word order (8.2.3.4) | Subject, then predicate, then object: «Пользователь выполняет работу.» | Subject at the end or direct object before the verb: «Работу выполняет пользователь.» With two inanimate nouns this is a real ambiguity, not style. |
| Plural imperative, verb first (8.2.3.9, 8.2.5.3) | «Откройте файл.» A condition may come first: «Если файл не найден, создайте файл.» (8.2.7) | «Открой файл.» «Открыть файл.» «Необходимо открыть файл.» «Файл откройте.» |
| One command per sentence (8.2.5.2) | «Откройте файл. Прочитайте строку 3.» This rule applies to instructions only, not to descriptions. | «Откройте файл и прочитайте строку 3, затем сверьте её с эталоном.» Two commands in one sentence only if the actions are simultaneous. |
| Sentence length (8.2.5.1, 8.2.6.1) | ≤20 words for instructions and descriptions both | Long sentences with several clauses. Count by the ГОСТ rules: bracketed text is a separate sentence; a number, an alphanumeric id, an abbreviation, a name, a warning label, or quoted text is one word. |
| Simple sentences (8.2.3.14) | Split a complex sentence into simple ones. If the steps must stay together, join them with a conjunction (8.2.3.12). A sentence with one subject and several predicates joined by «и», «а», «но», «или» is a simple sentence: keep it whole. Keep one condition with «или» in one sentence: «Так бывает, если запрос пролежал в очереди или пришёл повторно.» | A semicolon that joins clauses (skill: a semicolon is allowed only at the end of a list item, in the style of ГОСТ 2.105). A split that repeats the subject: «Сервис снимает привязку. Сервис удаляет аллокацию.» A split of one condition: «Так бывает, если запрос пролежал в очереди. Так бывает, если запрос пришёл повторно.» |
| Participle and gerund phrases (8.2.3.11) | «Знаки на самолёте делятся на два вида.» «Проверьте ответ. Затем запишите результат.» | «Знаки, расположенные на самолёте, ...» «Проверив ответ, запишите результат.» A single participle before its noun is fine: «настроенный сервер». |
| Noun chains (8.2.3.10) | ≤2 nouns in a row. Use a verb: «Проверьте, подключён ли клиент.» | «проверка состояния подключения клиента». If a fixed term must stay, expand its abbreviation once and use the abbreviation after. |
| Verb, not noun (8.2.3.10) | «Проверьте журнал.» «Замените фильтр.» | «Осуществите проверку журнала.» «Произведите замену фильтра.» |
| Clear antecedent (skill; 8.2.3.2) | Repeat the noun only when a pronoun could point to two nouns: «Модуль вызывает сервис. Сервис не отвечает.» Inside one sentence, use an impersonal form (8.2.3.3) instead of a repeat: «Если исход установить не удалось, хелпер помечает ошибку.» | «он», «его», «который» when two earlier nouns match in gender and number. A repeat of the subject of the previous sentence when the reader has one candidate. A repeat of a noun inside one sentence: «Если хелпер не установил исход, хелпер помечает ошибку.» |
| No omissions (8.2.3.15) | «Если запрос завершился ошибкой, повторите запрос через 5 с.» | A dash in place of a verb: «При ошибке — повтор через 5 с.» The copula dash between two nouns («Кэш — это хранилище») is grammar, not an omission. |
| Keep modality (section 6; skill) | Keep the strength: «должно», «необходимо» = requirement; «следует», «рекомендуется» = recommendation; «может» = possibility. | «следует проверить» → «Проверьте» in a description. «может вызвать» → «вызывает». |
| Paragraphs (8.2.6.2) | One topic per paragraph, ≤6 sentences | Several topics in one paragraph |
| Vertical lists (8.2.3.16) | A numbered or bulleted list for 3+ steps or conditions | A sequence buried in one prose sentence |
| Warnings (8.2.7) | Start with the command or the condition: «Перед удалением сделайте резервную копию. Удаление необратимо.» | The condition or the danger in the middle or at the end of a sentence |

### Lexical rules — direction of travel only

| Rule (ГОСТ clause) | Do | Don't | Why it is weaker here |
|---|---|---|---|
| One term, one concept (8.2.3.7; ГОСТ 2.105) | «каталог» every time | «каталог», «папка», «директория» for one thing | Consistency inside a text is checkable. Which term is approved needs the project ТБ. |
| Russian word over a foreign one (8.2.3.6; ГОСТ 2.105, 4.2) | «развернуть», «исправить», «пользователь» | «задеплоить», «пофиксить», «юзер» | Established terms with no Russian equivalent stay (API, JSON, коммит, токен). Identifiers and code stay untouched. Which borrowings count as established is a judgment call. |
| No slang, metaphors, or comparisons (8.2.3.5) | «Промахи кэша — частая проблема.» | «Промахи кэша — бич нагрузок на LLM.» | Slang is listable. A metaphor needs reading. |
| One meaning per word (8.2.4.5) | «допускает» for «permit», «разрешить» only for «resolve» | «Стратегия разрешает разрешить конфликт.» | Without a dictionary, the skill catches only the polysemy it knows. `references/writing-rules.md` lists the common cases. |
| Abbreviations (8.2.3.8, 9.4.6) | Expand at first use, then keep one form: «терминологическая база (ТБ)» | An abbreviation with no expansion, or two forms for one term | ГОСТ prefers short forms to save words. For a machine reader, the expansion at first use matters more than the saving. |
| «ё» where it changes the meaning (skill) | «Всё удалено.» | «Все удалено.» | Only for pairs like «всё/все». Full ё-spelling is not required. |

### Long documents

For a long document (an ADR, a design doc), add a «Термины» section before the first section that uses the terms (8.1.7). Define each term only from what the source states. Use the same term every time after the definition. Add a text diagram for a process with three or more stages when the source describes the stages in prose.

## Scan Checklist

These seven habits cover most of what makes machine-written Russian hard to parse. Scan for all seven before you rewrite anything.

1. **Synonym rotation** — one thing gets several names in one text («пользователь», «клиент», «юзер»). The reader cannot tell whether they are one thing or three. Fix: pick one name and use it every time.
2. **Filler and hedge stacking** — «следует отметить, что», «представляется возможным», «в целях обеспечения». Fix: state the claim, or delete it.
3. **Nominalization** — an action frozen into a noun («осуществить проверку», «произвести замену», «оказывать влияние»). Fix: use the verb («проверить», «заменить», «влиять»).
4. **Marketing adjectives** — «бесшовный», «инновационный», «мощный», «передовой», «молниеносный». Fix: delete, or replace with the measurement that earns the claim.
5. **Run-on sentences** — clauses joined by semicolons, chains of «который», participle and gerund phrases. Fix: one idea per sentence.
6. **Jargon anglicisms** — «задеплоить», «пофиксить», «заапрувить», «фича», «таска». Fix: the Russian word («развернуть», «исправить», «одобрить», «функция», «задача»).
7. **Ambiguous reference** — two nouns of one gender before «он», «его», «который», or two inanimate nouns around a verb in inverted order. Fix: repeat the noun and use direct order.

Items 1–6 are mechanical: you can point at the exact word. Item 7 needs reading, and the linter does not check it.

## Process

1. Pick the mode (Strict or УТР-flavored). Say which only when the user asked for the rule table.
2. Read the input once for meaning. Do not start rewriting before you understand what it must still say afterward.
3. Walk it sentence by sentence. Flag every violation from the rule tables and every habit from the Scan Checklist. In УТР-flavored mode, flag the lexical rules but do not enforce them. For a mechanical first pass, run the linter:
   ```bash
   python ~/.claude/skills/sim-tech-ru/scripts/utr-lint.py FILE
   python ~/.claude/skills/sim-tech-ru/scripts/utr-lint.py --max-words 25 FILE   # УТР-flavored mode
   python ~/.claude/skills/sim-tech-ru/scripts/utr-lint.py <<'EOF'
   текст для проверки
   EOF
   ```
   It checks sentence length by the ГОСТ counting rules, paragraph length, semicolon joins, nominalization, marketing adjectives, filler phrases, jargon, synonym rotation, dangling conjunctions in list items, passive voice, participle and gerund phrases, singular imperatives, infinitive instructions, noun chains, unexpanded abbreviations, and «все/всё». By design, it never flags hedges or modality. `--json` gives structured output, `--baseline N` tolerates N hard violations, `--disable rule1,rule2` silences named rules. Advisory findings are heuristics: re-read the sentence and decide.
4. Rewrite each flagged sentence to fix the violation and keep the original meaning exactly. If a rewrite would drop necessary precision (a safety condition, a scope qualifier, a number), keep the longer phrasing and flag it instead.
   - **Check modality before you commit to a rewrite.** Hedges («может», «возможно», «вероятно», «обычно», «около», «до») carry the author's confidence, and confidence is content. ГОСТ section 6 gives the requirement scale: «должно»/«необходимо» is a requirement, «следует» is a recommendation, «может» is a possibility. A shorter sentence that moves a claim up this scale is a different claim.
   - **Imperative and requirement strength.** In an instruction to the executor, «необходимо сделать X» becomes «Сделайте X» — ГОСТ does this in its own example (8.2.5.3). «следует сделать X» stays a recommendation: write «Рекомендуется сделать X» or keep «следует». Turn it into an imperative only if the source treats the step as required, and say so.
   - **Never add a fact the source did not state.** A rewrite that reads better because it supplies a cause, a frequency, or a mechanism has stopped being a rewrite.
   - **Never add an actor.** «Была проведена проверка» names no actor. Do not write «Мы провели проверку». Use the indefinite-personal form («Проверку провели») or name an actor only when the source names it.
   - **Do not guess a referent.** If the source itself is ambiguous («его» can mean the module or the service), do not pick one. Ask the user if one is present. Otherwise keep the source wording and report it (see Output Format).
5. Output the rewritten text (see Output Format). Keep the mode choice and the rule analysis internal unless the user asked to see them.
6. If the input already complies, say so. Do not force changes onto compliant text.

## Output Format

**Default: the rewritten text, and nothing else.** Most callers want a result they can paste into a tool description, an error string, or a prompt. Print the simplified text on its own. Do not add a preamble, a mode announcement, a violation count, a summary of changes, a rule table, or a closing offer.

When you write the result to a file, the file holds the rewritten text only. Do not add a note about the rewrite, the standard, or the source file. The «Термины» section and the diagrams from «Long documents» are part of the rewritten text, not notes. The two permitted lines below go to the chat, not to the file.

Two permitted additions, one line each, after the text. Omit each line when there is nothing to report:

- `Оставлено как есть: <фраза> — <точность, которая потерялась бы>` — step 4 kept a longer phrasing on purpose.
- `Неоднозначно в источнике: <фраза> — <варианты прочтения>` — the source allows two readings and you could not resolve them.

**On request: the rule table.** When the user asks to see the reasoning — «покажи изменения», «какие правила нарушены», «объясни правки», «до/после», "show the diff" — output this table instead:

```markdown
| Нарушенное правило | Исходный текст | Упрощённый текст |
|---|---|---|
| Страдательный залог (8.2.3.13) | «Файл удаляется агентом.» | «Агент удаляет файл.» |
| Отглагольное существительное (8.2.3.10) | «осуществите проверку журнала» | «проверьте журнал» |

Режим: строгий. Найдено нарушений: 7.
```

Follow the table with a one-line note on anything you deliberately did **not** simplify, and why.

## Boundaries

**Will:**
- Rewrite ambiguous or dense Russian into short, single-meaning, active-voice sentences with direct word order.
- Return the rewritten text alone by default, and name the rules it applied when the user asks.
- Preserve every fact, condition, number, and scope qualifier in the original.
- Preserve the strength of every hedge and every requirement, and add no claim, cause, or actor the source did not state.
- Suggest a one-line glossary entry for a domain term that must stay (8.1.7). In a long document, put the entries into a «Термины» section (see «Long documents»).

**Will not:**
- Claim that a term is approved. УТР has no fixed dictionary. Approval comes from the project terminology base.
- Simplify creative, marketing, or persuasive copy where voice and nuance are the point.
- Silently drop a safety condition, exception, or scope qualifier to shorten a sentence. It flags the trade-off instead.
- Turn «возможно, запрос завершился ошибкой» into «запрос завершился ошибкой», or «следует проверить» into «Проверьте» in a description. Losing a hedge or a modality level changes the claim.
- Pick one reading of an ambiguous source and present it as the meaning.
- Guarantee a ГОСТ-compliant document for aviation operational documentation. This is a general-purpose clarity tool built on УТР, not a certified authoring tool.
- Make weak content true or useful. УТР fixes the form of a text, not its substance. If the text has nothing to say, say so instead of polishing it.
- Shorten past the point of clarity. The goal is to remove ambiguity, not words. Stop when the sentence is unambiguous, not when it is shortest.

## Additional Resources

- **`references/writing-rules.md`** — ГОСТ Р 58049-2017 section 8.2 by clause, the modal verb scale, inconsistencies in the standard and how this skill resolves them, the STE100 ↔ УТР mapping, and a list of polysemous technical words.
- **`examples/before-after.md`** — the standard's own before/after examples with linter results, and agent-output examples built for this skill.
- **`scripts/utr-lint.py`** — deterministic, stdlib-only linter. Exit 1 when hard violations exceed `--baseline` (default 0). Advisory findings (passive voice, participles, gerunds, imperative, infinitive, noun chains, abbreviations, paragraph length, «все/всё») never fail the run. `--selftest` asserts, among other things, that hedges and modality pass clean.
