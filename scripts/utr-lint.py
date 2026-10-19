#!/usr/bin/env python3
"""Deterministic linter for the structural УТР rules in SKILL.md.

УТР is the simplified technical Russian of ГОСТ Р 58049-2017, section 8.2.
The checks are regex heuristics over Russian morphology, not a parser.
Without a dictionary they miss some forms and flag some false positives.
Hard findings are patterns that almost never have a legitimate use.
Advisory findings point at a construction to re-read.

Deliberately never flags hedges or modality (может, возможно, вероятно,
следует, рекомендуется): the skill treats confidence and requirement strength
as content, and a linter that pressures them out would rewrite claims.

Usage:
    utr-lint.py FILE [FILE ...]
    echo "текст" | utr-lint.py [--json]
    utr-lint.py --baseline 5 FILE       # pass unless hard violations exceed 5
    utr-lint.py --max-words 25 FILE     # soft-mode sentence cap
    utr-lint.py --disable passive-voice,participle FILE
    utr-lint.py --selftest

Exit 1 when hard violations exceed the baseline (default 0).
Advisory findings never fail the run.
Exit 2 on a usage error (unknown flag, bad value, unknown rule, unreadable file).
"""
import argparse
import bisect
import contextlib
import io
import json
import os
import re
import sys
import tempfile

HARD, ADVISORY = "hard", "advisory"

# ГОСТ Р 58049, 8.2.5.1 and 8.2.6.1: 20 words for instructions and descriptions.
MAX_WORDS = 20
# ГОСТ Р 58049, 8.2.6.2: six sentences per paragraph.
MAX_SENTENCES = 6

VOWELS = "аеёиоуыэюя"
CONSONANT = "[бвгджзклмнпрстфхцчшщ]"


def _rx(pattern):
    return re.compile(pattern, re.I)


def _starts(word, stems):
    return word.lower().startswith(stems)


# --- Lexical patterns -------------------------------------------------------

# Slang and anglicisms with a Russian equivalent (8.2.3.5, 8.2.3.6).
# Nouns that are established terms (релиз, коммит, тест) stay out; only their
# slang verb forms are listed.
JARGON = [
    (r"(?:за|пере|раз)?депло[а-яё]*", "развернуть, развёртывание"),
    (r"(?:по|за)?фикс(?!ир|ац|ат)[а-яё]*", "исправить, исправление"),
    (r"багфикс[а-яё]*", "исправление ошибки"),
    (r"баг(?:а|и|у|ом|ов|ам|ами|ах|е)?", "ошибка, дефект"),
    (r"(?:с|за|раз)?м[еёэ]рд?ж[а-яё]*", "слить ветки, слияние"),
    (r"(?:за)?релиз(?:и[тлшмв]|ну|ни\b)[а-яё]*", "выпустить"),
    (r"(?:за)?юз(?:ер|ать|аю|ает|ают|ал|ай|айте|ну|ни|нул)[а-яё]*", "пользователь, использовать"),
    (r"фич(?:а|и|у|ей|е|ам|ами|ах)?", "функция, возможность"),
    (r"таск(?:а|и|у|ой|е|ам|ами|ах|ов)?", "задача"),
    (r"апд[еэ]йт[а-яё]*", "обновление"),
    (r"(?:за)?ап+рув[а-яё]*", "одобрить, согласовать"),
    (r"(?:за|про)?чек(?:ни|нуть|ну|нул|нула|нули|ать|аю|ает|ают|ал|ала|али|айте|ните|нем)", "проверить"),
    (r"(?:за)?пуш(?:ить|ишь|ит|им|ите|ат|ил|ила|или|нуть|ни|ну|нул|ьте)", "отправить (push)"),
    (r"(?:за|про|от)?деба[гж][а-яё]*", "отладить, отладка"),
    (r"дедлайн[а-яё]*", "срок"),
    (r"вендор[а-яё]*", "поставщик"),
    (r"фидб[еэ]к[а-яё]*", "отзыв"),
    (r"скоуп[а-яё]*", "объём работ, границы"),
    (r"(?:за)?[эе]стим[еэ]йт[а-яё]*", "оценка"),
    (r"ишь?ю", "задача"),
    (r"(?:юз)?кейс(?:ы|а|ов|е|у|ом|ами|ах|ам)?", "случай, сценарий"),
    (r"фол+б[эе]к[а-яё]*", "резервный вариант"),
    (r"ретра(?:й|я|ю|ем|е|и|ев|ям|ями|ях|ить|ит|ят|ил|ила|или|ишь)", "повтор, повторить"),
    (r"(?:за)?импрув[а-яё]*", "улучшить"),
    (r"(?:за|про)?инстал+(?:ить|ишь|ит|им|ите|ят|ил|ила|или|ну|нуть|ни|ьте)", "установить"),
    (r"(?:за|раз|пере)?логин(?:ить|иться|ился|илась|ились|ься|ьтесь|ишься|ится|ьте)", "войти, выйти"),
    (r"(?:за|пере)?коннект[а-яё]*", "подключиться, подключение"),
    (r"рестарт(?:ну|ни|ова|ую|ует|уют|ану)[а-яё]*", "перезапустить"),
    (r"(?:за|про|от)?тест(?:ить|ишь|ит|им|ите|ят|ил|ила|или|ну|нуть|ни|ьте)", "проверить, протестировать"),
    (r"(?:за)?депрек[еэ]йт[а-яё]*", "объявить устаревшим"),
    (r"(?:за|от|про)?ревьюи(?:ть|шь|т|л|ла|ли|м|те)", "проверить, провести ревью"),
    (r"кликн[а-яё]*|кликай(?:те)?", "нажать"),
    (r"(?:за|по|про)?гугл(?:ить|ишь|ит|ил|ила|или|ю|и|ите)", "найти"),
    (r"(?:за)?сабмит[а-яё]*", "отправить"),
    (r"р[еи]с[её]рч[а-яё]*", "исследование"),
    (r"асап", "как можно скорее, конкретный срок"),
    (r"(?:за)?аплоад[а-яё]*", "загрузить"),
    (r"(?:за|с)?даунлоад[а-яё]*", "скачать"),
]

FILLER = _rx(
    r"\b(?:(?:следует|стоит|важно|нужно|необходимо|хотелось бы|хочется)\s+"
    r"(?:отметить|подчеркнуть|упомянуть|заметить)"
    r"|обратите внимание,?\s+(?:на то,?\s+)?что"
    r"|как (?:уже )?(?:было )?(?:сказано|отмечено|упомянуто|говорилось|упоминалось)"
    r"|(?:ни для кого )?не секрет,? что)\b"
)

MARKETING = _rx(
    r"\b(?:бесшовн[а-яё]*|инновационн[а-яё]*|революционн[а-яё]*"
    r"|передов(?:ой|ая|ое|ые|ого|ую|ым|ых|ыми)|высококачественн[а-яё]*"
    r"|первоклассн[а-яё]*|непревзойд[её]нн[а-яё]*|беспрецедентн[а-яё]*"
    r"|ультрасовременн[а-яё]*|молниеносн[а-яё]*"
    r"|мощн(?:ый|ая|ое|ые|ого|ую|ым|ых|ыми|ейш[а-яё]*)"
    r"|интуитивно понятн[а-яё]*|мирового уровня|не имеющ[а-яё]* аналогов"
    r"|лучш[а-яё]* в сво[её]м классе)\b"
)

# Support verb + action noun: «осуществить проверку», «произвести замену» (8.2.3.10).
SUPPORT_VERB = (
    r"(?:осуществ[а-яё]*|произвести|провести|произв[её]л[аио]?|пров[её]л[аио]?"
    r"|(?:произвед|производ|провед|провод|соверш|выполн|оказ|окаж|оказыв)"
    r"(?:ить|ите|ит|ят|ишь|ил|ила|или|ило|ять|яет|яют|яйте|ял|яла|яли|ать|ает"
    r"|ают|айте|ал|ала|али|ется|ются|ится|ятся|ёт|ет|ут|ют|ено|ена|ены|ен|ён))"
)
ADJECTIVE = r"[а-яё]+(?:ый|ий|ой|ую|ая|ое|ые|ых|ого|ей|ым|ими)"
ACTION_NOUN = (
    r"(?:[а-яё]{2,}(?:ни[еяюи]|нием|[тв]и[еяю]|[тв]ием|ци[яиюе]|цией|к[уаи]|кой)"
    r"|анализ|контроль|замен[уаы]|запуск|поиск|сброс|ремонт|монтаж|демонтаж"
    r"|осмотр|тест|расч[её]т|уч[её]т|помощь)"
)
NOMINALIZATION = _rx(
    r"\b" + SUPPORT_VERB + r"\s+(?:" + ADJECTIVE + r"\s+)?(" + ACTION_NOUN + r")\b"
)
# Nouns that name a thing to carry out, not a frozen action.
NOMINAL_KEEP = (
    "требовани", "задани", "инструкци", "указани", "операци", "функци",
    "транзакци", "услови", "действи", "миграци", "поручени", "распоряжени",
    "рекомендаци", "предписани", "обещани", "желани", "мисси", "продукци",
    "лини", "сделк",
)

# --- Grammatical patterns ---------------------------------------------------

# «был удалён», «будет создан», «были успешно получены».
PASSIVE_COMPOUND = _rx(
    r"\b(?:был|была|было|были|будет|будут|быть)\s+"
    r"(?:(?:[а-яё]+о|уже|ещё|еще|не)\s+)?"
    r"([а-яё]{2,}(?:[её]н|ан|ян|ят|ыт|ут)[аоы]?)\b"
)
# «удаляется», «выполняются»: reflexive present, often passive in technical text.
PASSIVE_REFLEXIVE = _rx(r"\b([а-яё]{3,}(?:ется|ются|ится|ятся|ётся))\b")
# Reflexive verbs that are intransitive in ordinary use, and reflexive modality
# markers («рекомендуется», «допускается»): modality is content, never flagged.
REFLEXIVE_KEEP_STEMS = (
    "рекоменду", "допуска", "разреша", "запреща", "предполага", "ожида",
    "планиру", "подразумева",
    "явля", "наход", "оста", "станов", "начина", "начн", "заканчива", "законч",
    "конча", "появля", "появит", "исчеза", "отлича", "относ", "каж", "нрав",
    "удаёт", "удает", "пыта", "стрем", "нужда", "сомнева", "надеет", "улыба",
    "смеёт", "смеет", "занима", "обща", "соглаша", "ошиба", "случа", "требу",
    "получа", "содерж", "хоч", "приход", "обраща", "подключа", "соединя",
    "заверш", "меня", "увеличива", "уменьша", "опира", "стара", "движ",
    "собира", "называ", "полага", "свод", "состо", "держ", "слома", "лома",
    "враща", "стесня",
)
REFLEXIVE_KEEP_WORDS = {"учится", "учатся", "боится", "боятся"}

PARTICIPLE_FORMS = (
    r"(?:(?:ущ|ющ|ащ|ящ|вш|енн|ённ|анн|янн)"
    r"(?:ий|ая|ее|ие|его|ему|им|ем|ей|ую|их|ими|ый|ое|ые|ого|ому|ым|ом|ой|ых|ыми)"
    r"|[аяу]ем(?:ый|ая|ое|ые|ого|ому|ым|ом|ой|ых|ыми|ую)"
    r"|(?:им|ыт|ут|ят)(?:ый|ая|ое|ые|ого|ому|ым|ых|ыми|ую))"
)
# A participle right after a comma opens a postpositive participial phrase:
# «Знаки, расположенные на самолёте, ...» (8.2.3.11).
PARTICIPLE = _rx(r",\s*(?:не\s+)?([а-яё]{2,}" + PARTICIPLE_FORMS + r"(?:ся|сь)?)\b")
PARTICIPLE_KEEP_STEMS = (
    "следующ", "текущ", "будущ", "настоящ", "подходящ", "входящ", "исходящ",
    "ведущ", "блестящ", "бывш", "вышестоящ", "нижестоящ", "необходим", "любим",
    "видим", "допустим", "совместим", "независим", "значим", "неотъемлем", "неуязвим", "невидим",
    "неделим", "данн", "странн", "туманн", "желанн", "пространн", "деревянн",
    "стеклянн", "оловянн", "военн", "ценн", "бесценн", "драгоценн", "священн",
    "пят", "десят", "девят", "свят", "крут", "лют", "сыт",
)
PARTICIPLE_ADJECTIVE = re.compile(r"ственн|менн|венн")

# Gerund suffixes that are unambiguous anywhere: «используя», «проверяя».
GERUND_STRONG = _rx(
    r"\b([а-яё]{2,}(?:вшись|ясь|[жчшщ]ась|уя|юя|ывая|шивая|авая|ляя|ряя"
    r"|[еаолчс]няя))\b"
)
# Gerund suffixes shared with nouns («проверив» / «архив»): only after a comma
# or at a sentence start.
GERUND_CONTEXT = _rx(
    r"\b([а-яё]{2,}" + CONSONANT + r"(?:ив|ыв|ав|яв|ев)|[а-яё]{2,}ея)\b"
)
GERUND_KEEP = {
    "ржавая", "кровавая", "лукавая", "величавая", "паршивая", "фальшивая",
    "архив", "массив", "курсив", "мотив", "актив", "позитив", "негатив",
    "коллектив", "объектив", "примитив", "перспектив", "директив",
    "альтернатив", "императив", "нарратив", "креатив", "детектив",
    "локомотив", "рецидив", "прилив", "отлив", "залив", "пролив", "разлив",
    "налив", "взрыв", "порыв", "разрыв", "перерыв", "отрыв", "обрыв",
    "надрыв", "призыв", "отзыв", "позыв", "состав", "устав", "сплав", "рукав",
    "держав", "застав", "оправ", "переправ", "забав", "сустав", "анклав",
    "напев", "посев", "запев", "красив", "счастлив", "ленив", "справедлив",
    "терпелив", "правдив", "болтлив", "молчалив", "игрив", "учтив",
    "идея", "батарея", "галерея", "аллея", "лотерея", "затея", "змея",
    "панацея", "орхидея", "ливрея", "эпопея", "корея",
}
# Unordered markers, numbered markers, and the lettered «а)» style of ГОСТ 2.105.
LIST_MARKER = r"(?:[-*+]|[0-9]+[.)]|[а-яёa-z]\))"
GERUND_LEFT_EDGE = re.compile(
    r"(?:^|[,.!?:;—–(])\s*$|^\s*(?:>\s*)*(?:" + LIST_MARKER + r"|#+)\s*$")

# Imperative singular (8.2.3.9 forbids it). A whitelist of frequent verbs plus
# endings that are rare outside imperatives.
IMPERATIVE_SG_WORDS = {
    "удали", "запусти", "перезапусти", "пропусти", "установи", "сохрани",
    "выполни", "напиши", "запиши", "перепиши", "найди", "верни", "убери",
    "сотри", "измени", "обнови", "примени", "заверши", "включи", "выключи",
    "отключи", "подключи", "сообщи", "учти", "укажи", "покажи", "скажи",
    "выведи", "опиши", "повтори", "сравни", "объясни", "спроси", "уточни",
    "реши", "пиши", "смотри", "посмотри", "говори", "ответь", "отметь",
    "открой", "закрой", "настрой", "построй", "перестрой", "раскрой", "скрой",
    "устрой", "прочти", "запомни", "помни", "забудь", "будь", "жди",
    "подожди", "перейди", "войди", "выйди", "возьми", "сними", "прими",
    "отмени", "замени", "перемести", "очисти", "собери", "разбери", "оцени",
    "определи", "выбери", "получи", "загрузи", "следи", "ищи", "иди",
    "приведи", "переведи", "введи", "сократи", "упрости", "расскажи",
    "перечисли", "приложи", "помоги", "дай", "создай", "сделай",
}
IMPERATIVE_SG_ENDING = re.compile(r"(?:[аяую]й|ерь|вь|ись|йся)$")
IMPERATIVE_SG_NOT = {
    "случай", "край", "чай", "май", "рай", "сарай", "обычай", "урожай",
    "китай", "лишай", "каравай", "трамвай", "негодяй", "лентяй", "буй",
    "теперь", "дверь", "зверь", "потерь", "кровь", "любовь", "бровь",
    "морковь", "обувь", "церковь", "свекровь",
}

# «Необходимо открыть файл» as an instruction (8.2.3.9, 8.2.5.3).
MODAL_INFINITIVE = _rx(
    r"^(?:необходимо|нужно|надо|требуется)\s+(?:[а-яё]+\s+)?[а-яё]{2,}(?:ть|ти|чь)(?:ся|сь)?\b"
)
# «Открыть файл.» as a list step.
BARE_INFINITIVE = _rx(r"^[а-яё]{3,}(?:ть|ти|чь)(?:ся|сь)?$")
INFINITIVE_NOT = {
    "путь", "часть", "сеть", "память", "область", "власть", "страсть", "честь",
    "весть", "повесть", "смерть", "треть", "нить", "медь", "суть", "ртуть",
    "скатерть", "мать", "есть", "опять", "пусть", "чуть", "речь", "печь",
    "ночь", "дочь", "пути", "сети", "части", "памяти", "области", "власти",
    "почти", "сути", "нити", "смерти", "трети", "чести",
}

# Three or more nouns in a row (8.2.3.10). Matches common noun suffixes only.
NOUNISH = (
    r"[а-яё]{3,}(?:ние|ния|нию|нием|нии|ний|тие|тия|тии|ция|ции|цию|цией|ций"
    r"|ость|ости|остью|ство|ства|ству|ством|стве|тель|теля|телю|телем|теле"
    r"|телей|ностей|ка|ки|ку|кой|ке|ов|ев)"
)
NOUN_CHAIN = _rx(r"\b(?:" + NOUNISH + r"\s+){2,}" + NOUNISH + r"\b")

# «все готово» reads as «all (people) ready»; «всё» means «everything».
YO_ALL = _rx(r"\b(все)\s+([а-яё]+о|равно)\b")
YO_ALL_NOT = {"его", "кого", "чего", "ничего", "него"}

# Cyrillic all-caps tokens of 2-6 letters, outside alphanumeric ids like 15-СЦС-45.
ABBREVIATION = re.compile(r"(?<![\w-])([А-ЯЁ]{2,6})(?![\w-])")
ABBREVIATION_ALLOW = {
    "РФ", "СССР", "США", "ЕС", "ООН", "ГОСТ", "ИИ", "ПО", "ОС", "ООО", "ОАО",
    "ЗАО", "ПАО", "АО", "ИП", "ИНН", "ФЗ", "ГК", "НЕ", "НЕТ", "ДА", "ИЛИ",
    "ВАЖНО", "НУЖНО", "ВСЕГДА", "ТОЛЬКО", "НЕЛЬЗЯ", "ЕСЛИ", "ВСЕ", "ВСЁ",
    "СТОП", "ОПАСНО", "ОЧЕНЬ", "СРАЗУ", "ЭТО", "КАК", "ЧТО",
}

# --- Rule table -------------------------------------------------------------


def _semicolon_keep(line, match, ctx):
    # ГОСТ 2.105 list style ends items with «;». Only a clause join is flagged.
    return not (ctx["in_list"] and not line[match.end():].strip())


def _nominal_keep(line, match, ctx):
    return not _starts(match.group(1), NOMINAL_KEEP)


def _reflexive_keep(line, match, ctx):
    word = match.group(1).lower()
    return word not in REFLEXIVE_KEEP_WORDS and not word.startswith(REFLEXIVE_KEEP_STEMS)


def _participle_keep(line, match, ctx):
    word = match.group(1).lower()
    return not (word.startswith(PARTICIPLE_KEEP_STEMS) or PARTICIPLE_ADJECTIVE.search(word))


def _gerund_strong_keep(line, match, ctx):
    return match.group(1).lower() not in GERUND_KEEP


def _gerund_context_keep(line, match, ctx):
    if match.group(1).lower() in GERUND_KEEP:
        return False
    left = line[:match.start()].rstrip("*_«\"'“„ ")
    return bool(GERUND_LEFT_EDGE.search(left))


def _yo_keep(line, match, ctx):
    return match.group(1) in ("все", "Все") and match.group(2).lower() not in YO_ALL_NOT


# (rule id, level, pattern, message, keep filter or None)
RULES = [
    ("semicolon", HARD, re.compile(r";"),
     "Semicolon joins clauses. Split into simple sentences (8.2.3.14). "
     "A semicolon at the end of a list item is allowed.", _semicolon_keep),
    ("filler-phrase", HARD, FILLER,
     "Filler that announces instead of stating. Delete it and state the fact. "
     "For a warning, write «Внимание!».", None),
    ("marketing-adjective", HARD, MARKETING,
     "Marketing adjective. Delete it, or replace it with the measurement "
     "that earns the claim.", None),
    ("nominalization", HARD, NOMINALIZATION,
     "Action frozen into a noun. Use the verb: «проверьте журнал», "
     "not «осуществите проверку журнала» (8.2.3.10).", _nominal_keep),
    ("passive-voice", ADVISORY, PASSIVE_COMPOUND,
     "Passive voice. Name the actor: «Агент удалил файл», not «Файл был удалён "
     "агентом» (8.2.3.13). Keep it only if the actor is unknown or irrelevant.", None),
    ("passive-voice", ADVISORY, PASSIVE_REFLEXIVE,
     "Possible passive voice. Name the actor: «Пользователь выполняет работу», "
     "not «Работа выполняется пользователем» (8.2.3.3, 8.2.3.4). Keep it only "
     "if the actor is unknown or irrelevant.", _reflexive_keep),
    ("participle", ADVISORY, PARTICIPLE,
     "Participial phrase after a comma. Replace it: «Знаки на самолёте», "
     "not «Знаки, расположенные на самолёте» (8.2.3.11).", _participle_keep),
    ("gerund", ADVISORY, GERUND_STRONG,
     "Gerund phrase. Split it into a separate sentence: «Проверьте ответ. "
     "Затем ...», not «Проверяя ответ, ...» (8.2.3.11).", _gerund_strong_keep),
    ("gerund", ADVISORY, GERUND_CONTEXT,
     "Possible gerund phrase. Split it into a separate sentence: «Проверьте "
     "ответ. Затем ...», not «Проверив ответ, ...» (8.2.3.11).", _gerund_context_keep),
    ("noun-chain", ADVISORY, NOUN_CHAIN,
     "Possible chain of 3+ nouns. Use a verb or split it: «Проверьте, подключён "
     "ли клиент», not «проверка состояния подключения клиента» (8.2.3.10).", None),
    ("yo-ambiguity", ADVISORY, YO_ALL,
     "«все» here can read as «all (people)». Write «всё» if the meaning "
     "is «everything».", _yo_keep),
]
for _pattern, _suggestion in JARGON:
    RULES.append((
        "jargon", HARD, _rx(r"\b(?:" + _pattern + r")\b"),
        f"Slang or anglicism. Use the Russian equivalent: {_suggestion} "
        "(8.2.3.5, 8.2.3.6).", None))

# One term, one concept (8.2.3.7, ГОСТ 2.105). Each group names one action or
# object. Members must be interchangeable in technical text.
SYNONYM_GROUPS = [
    (("проверить", r"провер[а-яё]*"), ("верифицировать", r"верифи[цк][а-яё]*"),
     ("удостовериться", r"удостовер[а-яё]*"), ("валидировать", r"валидир[а-яё]*")),
    (("удалить", r"удал(?!ённ|енн|ец|ь\b|ой|ого|ая|ые|ых|ом)[а-яё]*"),
     ("стереть", r"(?:стере(?:ть|ться)|сотр(?:и|ите|ёт|ет|ут|ём|ем)|стира(?:ть|ет|ют|ние|й|йте))"),
     ("уничтожить", r"уничтож[а-яё]*")),
    (("запустить", r"запус[кт][а-яё]*"), ("стартовать", r"старт(?:ова|ану|ует|уют)[а-яё]*"),
     ("инициировать", r"инициир[а-яё]*")),
    (("остановить", r"останов[а-яё]*"), ("прекратить", r"прекра[тщ][а-яё]*"),
     ("терминировать", r"терминир[а-яё]*")),
    (("показать", r"пока(?:з(?!ател)|ж)[а-яё]*"), ("отобразить", r"отобра[зж][а-яё]*")),
    (("использовать", r"использ[а-яё]*"), ("задействовать", r"задейств[а-яё]*")),
    (("исправить", r"исправ(?!н)[а-яё]*"), ("починить", r"почин(?:и|ит|ят|ить|ил|ка)[а-яё]*"),
     ("устранить", r"устран[а-яё]*")),
    (("отправить", r"отправ(?!н)[а-яё]*"),
     ("послать", r"(?:посла(?:ть|л|ла|ли)|пошл(?:и|ите|ёт|ет|ют))")),
    (("получить", r"получ[а-яё]*"), ("извлечь", r"извле[кч][а-яё]*")),
    (("изменить", r"измен[а-яё]*"), ("модифицировать", r"модифи[цк][а-яё]*")),
    (("каталог", r"каталог[а-яё]*"), ("папка", r"папк[а-яё]*"),
     ("директория", r"директори[а-яё]*")),
]
SYNONYM_PATTERNS = [
    [(label, _rx(r"\b" + pattern + r"\b")) for label, pattern in group]
    for group in SYNONYM_GROUPS
]

# --- Markdown structure -----------------------------------------------------

CODE_FENCE = re.compile(r"^(```|~~~)")
INLINE_CODE = re.compile(r"`[^`]*`")
LIST_ITEM_START = re.compile(
    r"^(?P<indent> {0,3})(?P<marker>" + LIST_MARKER + r")(?P<gap> +)(?P<body>.*)$"
)
CONJUNCTION_END = _rx(r"(?:^|\s)(?:и|или|либо|а также|а|но)\s*$")
TABLE_SEPARATOR_CELL = re.compile(r"^:?-{3,}:?$")
# Headings, thematic breaks, front-matter delimiters, and HTML lines stand alone.
STANDALONE_LINE = re.compile(r"^ {0,3}(?:#|<|(?:[-*_=] *){3,}$)")
HEADING_PREFIX = re.compile(r"^ {0,3}#{1,6}\s+")
BLOCKQUOTE_PREFIX = re.compile(r"^ {0,3}(?:> ?)+")
# Any list marker at any depth starts a new prose block. The match covers the
# marker and the spaces after it.
ANY_LIST_ITEM = re.compile(r"^\s*" + LIST_MARKER + r"(?:\s+|$)")

# --- Sentences and word counts ----------------------------------------------

# A token that ends in terminal punctuation, optionally followed by closing
# quotes, brackets, or Markdown emphasis markers ("**Итог.**").
SENTENCE_END = re.compile(r"[.!?…][\"'”’»)\]*_]*$")
OPENERS = "\"'“‘„«([*_"
# Abbreviations that never end a sentence.
ABBREVIATIONS_NEVER_END = {
    "см.", "рис.", "табл.", "напр.", "ср.", "ок.", "ст.", "гл.", "разд.",
    "прил.", "ул.", "им.", "т.", "vs.", "cf.", "approx.", "mr.", "mrs.",
    "ms.", "dr.", "fig.", "no.",
}
# Abbreviations that end a sentence only before a capitalized word:
# «и т. д. Затем», but «п. 8.2».
ABBREVIATIONS_MAYBE_END = {
    "др.", "пр.", "д.", "п.", "пп.", "е.", "г.", "гг.", "в.", "вв.", "тыс.",
    "млн.", "млрд.", "руб.", "коп.", "мин.", "макс.", "стр.", "с.", "etc.",
}
DOTTED_ABBREVIATION = re.compile(r"(?:[^\W\d_]\.){2,}")
SINGLE_LETTER = re.compile(r"[^\W\d_]\.")
QUOTED = re.compile(r"«[^«»]*»|„[^„“]*“|“[^“”]*”|\"[^\"]*\"")
PARENTHETICAL = re.compile(r"\([^()]*\)")
DIGIT_GROUP = re.compile(r"(?<=\d)[   ](?=\d{3}\b)")
WORDY = re.compile(r"[^\W_]")


def _mask_inline_code(text):
    """Replace code spans with zeros of equal length.

    Columns stay true, the span counts as one word (8.2.5.1: names count as one
    word), and no Russian pattern can match inside it.
    """
    return INLINE_CODE.sub(lambda match: "0" * len(match.group(0)), text)


def _count_words(text):
    """Count words by the rules of ГОСТ Р 58049, 8.2.5.1, note.

    Quoted text counts as one word. A number with digit-group spaces counts as
    one word. Tokens without letters or digits (dashes, bullets) are not words.
    The caller removes bracketed text: it counts as a separate sentence.
    """
    text = QUOTED.sub(" Q ", text)
    text = DIGIT_GROUP.sub("", text)
    return sum(1 for token in text.split() if WORDY.search(token))


def _split_parentheticals(sentence):
    inner = PARENTHETICAL.findall(sentence)
    return PARENTHETICAL.sub(" ", sentence), [part[1:-1] for part in inner]


def _sentence_starts(text):
    """Return the offset of each sentence start in text.

    A sentence ends at a word that ends in terminal punctuation, after any
    closing quotes or brackets. Known abbreviations and initials do not end a
    sentence; some end it only before a capitalized word.
    One pass over the words keeps the cost linear in the text length.
    """
    words = list(re.finditer(r"\S+", text))
    if not words:
        return [0]
    starts = [words[0].start()]
    for word, next_word in zip(words, words[1:]):
        end = SENTENCE_END.search(word.group())
        if not end:
            continue
        core = word.group()[:end.start() + 1].lstrip(OPENERS)
        lower = core.lower()
        next_capital = next_word.group().lstrip(OPENERS)[:1].isupper()
        if lower in ABBREVIATIONS_NEVER_END:
            continue
        if SINGLE_LETTER.fullmatch(core) and core[0].isupper():
            continue  # an initial: «А. С. Пушкин»
        if ((lower in ABBREVIATIONS_MAYBE_END or DOTTED_ABBREVIATION.fullmatch(core)
                or SINGLE_LETTER.fullmatch(core)) and not next_capital):
            continue
        starts.append(next_word.start())
    return starts


def _first_words(sentence, count=3):
    words = []
    for token in sentence.split()[:count + 2]:
        word = token.strip(OPENERS).rstrip(".,:;!?…»\"'”)]*_").lower()
        if word:
            words.append(word)
    while words and words[0] in ("не", "пожалуйста"):
        words.pop(0)
    return words


def _is_imperative_singular(word):
    if not re.fullmatch(r"[а-яё]+", word):
        return False
    if word in IMPERATIVE_SG_WORDS:
        return True
    if word in IMPERATIVE_SG_NOT or word.endswith("пись"):
        return False
    return bool(IMPERATIVE_SG_ENDING.search(word))


def _is_bare_infinitive(word):
    if word in INFINITIVE_NOT or word.endswith(("ость", "ости")):
        return False
    return bool(BARE_INFINITIVE.match(word))


def _block_findings(pieces, filename, max_words, is_list):
    """Check sentence-level rules in one prose block.

    pieces is a list of (lineno, source_column, text) tuples. The texts are
    joined with spaces, so a sentence wrapped across source lines is counted
    once, and each finding points at the line and column where it starts.
    """
    if not pieces:
        return []
    offsets, position = [], 0
    for _, _, text in pieces:
        offsets.append(position)
        position += len(text) + 1
    joined = " ".join(text for _, _, text in pieces)
    if not joined.strip():
        return []

    def locate(start):
        index = bisect.bisect_right(offsets, start) - 1
        lineno, source_column, _ = pieces[index]
        return lineno, source_column + start - offsets[index] + 1

    def add(start, rule, level, match, message):
        lineno, col = locate(start)
        findings.append({"file": filename, "line": lineno, "col": col,
                         "rule": rule, "level": level, "match": match,
                         "message": message})

    findings = []
    starts = _sentence_starts(joined)
    for number, (start, end) in enumerate(zip(starts, starts[1:] + [len(joined)])):
        sentence = joined[start:end]
        outer, inner_parts = _split_parentheticals(sentence)
        n = _count_words(outer)
        if n > max_words:
            add(start, "long-sentence", HARD, f"{n} words",
                f"Sentence has {n} words (cap {max_words}). Split it "
                "(8.2.5.1, 8.2.6.1).")
        for inner in inner_parts:
            n = _count_words(inner)
            if n > max_words:
                add(start, "long-sentence", HARD, f"{n} words in brackets",
                    f"Bracketed text has {n} words (cap {max_words}). Bracketed "
                    "text counts as a separate sentence (8.2.5.1).")
        words = _first_words(sentence)
        if not words:
            continue
        if _is_imperative_singular(words[0]):
            add(start, "imperative-singular", ADVISORY, words[0],
                "Singular imperative. Use the plural: «проверьте», not «проверь» "
                "(8.2.3.9, 8.2.5.3).")
        if MODAL_INFINITIVE.match(sentence.lstrip(OPENERS + " ")):
            add(start, "infinitive-instruction", ADVISORY, " ".join(words[:2]),
                "If this is an instruction, use the plural imperative: «Откройте "
                "файл», not «Необходимо открыть файл» (8.2.5.3). Requirement "
                "strength stays the same.")
        # A lowercase item continues a lead-in («Рекомендуется: - использовать»).
        elif (is_list and number == 0 and _is_bare_infinitive(words[0])
                and sentence.lstrip(OPENERS + " ")[:1].isupper()):
            add(start, "infinitive-instruction", ADVISORY, words[0],
                "Step written as an infinitive. Use the plural imperative: "
                "«Откройте файл», not «Открыть файл» (8.2.3.9, 8.2.5.3).")
    if len(starts) > MAX_SENTENCES:
        add(starts[0], "long-paragraph", ADVISORY, f"{len(starts)} sentences",
            f"Paragraph has {len(starts)} sentences (cap {MAX_SENTENCES}). Keep "
            "one topic per paragraph and split it (8.2.6.2).")
    return findings


# --- Markdown tables and lists ----------------------------------------------


def _leading_spaces(line):
    return len(line) - len(line.lstrip(" "))


def _is_list_continuation(line, content_indent):
    if not line.strip():
        return True
    if LIST_ITEM_START.match(line):
        return False
    return _leading_spaces(line) >= content_indent


def _split_table_row(line):
    """Return trimmed table cells and their zero-based source columns.

    A pipe must separate at least two cells. Escaped pipes stay in their cell.
    This implements only the ordinary Markdown table shape: enough to tell a
    table from prose that happens to contain a pipe.
    """
    left = len(line) - len(line.lstrip())
    right = len(line.rstrip())
    content = line[left:right]
    if "|" not in content:
        return None
    if content.startswith("|"):
        content = content[1:]
        left += 1
    if content.endswith("|"):
        content = content[:-1]
    raw_cells = re.split(r"(?<!\\)\|", content)
    if len(raw_cells) < 2:
        return None

    cells = []
    column = left
    for raw_cell in raw_cells:
        leading = len(raw_cell) - len(raw_cell.lstrip())
        cells.append((raw_cell.strip(), column + leading))
        column += len(raw_cell) + 1
    return cells


def _markdown_table_cells(lines):
    """Map ordinary Markdown table rows to their prose cells.

    The separator row anchors detection, so pipe-containing prose is not
    treated as a table. Both leading-pipe and no-leading-pipe table styles are
    accepted when their header and body use the same number of cells.
    """
    table_cells = {}
    index = 1
    while index < len(lines):
        separator = _split_table_row(lines[index])
        header = _split_table_row(lines[index - 1])
        if (not separator or not header or len(separator) != len(header)
                or not all(TABLE_SEPARATOR_CELL.fullmatch(cell)
                           for cell, _ in separator)):
            index += 1
            continue

        table_cells[index - 1] = header
        table_cells[index] = []
        index += 1
        while index < len(lines):
            row = _split_table_row(lines[index])
            if not row or len(row) != len(separator):
                break
            table_cells[index] = row
            index += 1
    return table_cells


def _dangling_conjunction_findings(text, filename):
    lines = text.splitlines()
    findings = []
    in_fence = False
    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if CODE_FENCE.match(stripped):
            in_fence = not in_fence
            index += 1
            continue
        if in_fence:
            index += 1
            continue
        start = LIST_ITEM_START.match(line)
        if not start:
            index += 1
            continue

        content_indent = (len(start.group("indent"))
                          + len(start.group("marker"))
                          + len(start.group("gap")))
        item_lines = [(index, start.group("body"))]
        next_index = index + 1
        item_fence = False
        while next_index < len(lines):
            candidate = lines[next_index]
            if CODE_FENCE.match(candidate.strip()):
                # Fence delimiters are state markers, not meaningful item lines.
                item_fence = not item_fence
                next_index += 1
                continue
            if item_fence:
                next_index += 1
                continue
            if not _is_list_continuation(candidate, content_indent):
                break
            item_lines.append((next_index, candidate))
            next_index += 1

        meaningful = []
        for line_index, item_line in item_lines:
            # Code spans stay as neutral operands; their contents are ignored.
            cleaned = INLINE_CODE.sub(" CODE ", item_line).strip()
            if cleaned:
                meaningful.append((line_index, cleaned))
        conjunction = None
        if meaningful:
            end_line_index, end_line = meaningful[-1]
            conjunction = CONJUNCTION_END.search(end_line)
        if conjunction:
            if end_line_index == index:
                finding_line = index + 1
                finding_col = start.start("marker") + 1
            else:
                raw_end_line = next(raw for line_index, raw in item_lines
                                    if line_index == end_line_index)
                raw_conjunction = CONJUNCTION_END.search(_mask_inline_code(raw_end_line))
                finding_line = end_line_index + 1
                finding_col = raw_conjunction.start() + 1 if raw_conjunction else 1
            findings.append({
                "file": filename, "line": finding_line, "col": finding_col,
                "rule": "dangling-conjunction", "level": HARD, "match": end_line,
                "message": "List item ends with a conjunction. Complete the item "
                           "or join it with the next item.",
            })
        index = next_index
    return findings


def _abbreviation_findings(prose, filename):
    """Flag the first use of each abbreviation that the text never expands."""
    text = "\n".join(line for _, _, line in prose)
    findings, seen = [], set()
    for lineno, source_column, line in prose:
        for match in ABBREVIATION.finditer(line):
            abbr = match.group(1)
            if abbr in seen or abbr in ABBREVIATION_ALLOW:
                continue
            seen.add(abbr)
            escaped = re.escape(abbr)
            defined = (f"({abbr})" in text
                       or re.search(r"(?<![\w-])" + escaped + r"\s*(?:\(|—|–|-\s)", text))
            if not defined:
                findings.append({
                    "file": filename, "line": lineno,
                    "col": source_column + match.start() + 1,
                    "rule": "undefined-abbreviation", "level": ADVISORY,
                    "match": abbr,
                    "message": f"Abbreviation «{abbr}» is never expanded. Expand it "
                               "at first use: «терминологическая база (ТБ)» "
                               "(8.2.3.8, 9.4.6).",
                })
    return findings


def lint(text, filename="<stdin>", max_words=MAX_WORDS):
    findings = []
    words_total = 0
    in_fence = False
    lines = text.splitlines()
    table_cells = _markdown_table_cells(lines)
    # first occurrence of each synonym-group member: (group_idx, label) -> (line, col, match)
    seen_synonyms = {}
    # consecutive prose lines form one block, so wrapped sentences count once
    block = []
    block_is_list = [False]
    prose = []
    in_quote = False
    in_list = False
    previous_blank = False

    def flush():
        findings.extend(_block_findings(block, filename, max_words, block_is_list[0]))
        block.clear()
        block_is_list[0] = False

    for lineno, raw_line in enumerate(lines, 1):
        if CODE_FENCE.match(raw_line.strip()):
            flush()
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        segments = table_cells.get(lineno - 1, [(raw_line, 0)])
        is_table = (lineno - 1) in table_cells
        quote = BLOCKQUOTE_PREFIX.match(raw_line)
        is_quote = bool(quote)
        # judge block boundaries on the text inside any blockquote prefix
        quote_end = quote.end() if quote else 0
        content = raw_line[quote_end:]
        standalone = STANDALONE_LINE.match(content)
        list_start = None if is_table else ANY_LIST_ITEM.match(content)
        blank = not content.strip()
        if is_table or blank or standalone or list_start or is_quote != in_quote:
            flush()
        in_quote = is_quote
        if list_start:
            in_list = True
            block_is_list[0] = True
        elif is_table or standalone or (previous_blank and not blank
                                        and _leading_spaces(content) == 0):
            in_list = False
        previous_blank = blank
        ctx = {"in_list": in_list}

        for segment, source_column in segments:
            line = _mask_inline_code(segment)
            words_total += _count_words(line)
            for rule_id, level, pattern, msg, keep in RULES:
                for m in pattern.finditer(line):
                    if keep and not keep(line, m, ctx):
                        continue
                    findings.append({"file": filename, "line": lineno,
                                     "col": source_column + m.start() + 1,
                                     "rule": rule_id, "level": level,
                                     "match": m.group(0), "message": msg})
            for gi, group in enumerate(SYNONYM_PATTERNS):
                for label, pattern in group:
                    if (gi, label) in seen_synonyms:
                        continue
                    m = pattern.search(line)
                    if m:
                        seen_synonyms[(gi, label)] = (
                            lineno, source_column + m.start() + 1, m.group(0))
            # markup prefixes (quote, list marker, heading) are not words
            skip = 0
            if not is_table:
                skip = quote_end
                prefix = list_start or HEADING_PREFIX.match(content)
                if prefix:
                    skip += prefix.end()
            if line[skip:].strip():
                block.append((lineno, source_column + skip, line[skip:]))
                prose.append((lineno, source_column + skip, line[skip:]))
            if is_table:
                flush()  # each table cell is its own block
        if standalone:
            flush()
    flush()
    # synonym rotation: flag each member after the first, at its first occurrence
    for gi, group in enumerate(SYNONYM_PATTERNS):
        present = sorted((seen_synonyms[(gi, label)], label)
                         for label, _ in group if (gi, label) in seen_synonyms)
        if len(present) > 1:
            first_label = present[0][1]
            for (lineno, col, match), label in present[1:]:
                findings.append({"file": filename, "line": lineno, "col": col,
                                 "rule": "synonym-rotation", "level": HARD,
                                 "match": match,
                                 "message": f"«{label}» and «{first_label}» name the same "
                                            "thing. Pick one term and use it every time "
                                            "(8.2.3.7)."})
    findings.extend(_dangling_conjunction_findings(text, filename))
    findings.extend(_abbreviation_findings(prose, filename))
    findings.sort(key=lambda f: (f["line"], f["col"]))
    return findings, words_total


def report(findings, words_total, as_json, hard_count, baseline):
    rate = round(len(findings) * 100 / words_total, 1) if words_total else 0.0
    if as_json:
        print(json.dumps({"violations": findings, "count": len(findings),
                          "hard_count": hard_count, "baseline": baseline,
                          "words": words_total, "per_100_words": rate},
                         ensure_ascii=False, indent=2))
        return
    for f in findings:
        print(f"{f['file']}:{f['line']}:{f['col']} {f['rule']} ({f['level']}): "
              f"{f['message']} [{f['match']}]")
    print(f"\n{len(findings)} violations ({hard_count} hard, baseline {baseline}), "
          f"{words_total} words, {rate} per 100 words")
    print("Hedges and modality (может, возможно, вероятно, следует) are never "
          "flagged: confidence is content.")


# --- Self-test --------------------------------------------------------------


def _rules(text, **kwargs):
    return [f["rule"] for f in lint(text, **kwargs)[0]]


def selftest():
    bad = ("Файл удаляется агентом; задеплойте сервис. "
           "Осуществите проверку бесшовного журнала. "
           "Следует отметить, что отчёт был получен.")
    rules = set(_rules(bad))
    for expected in ("semicolon", "jargon", "nominalization", "marketing-adjective",
                     "passive-voice", "filler-phrase"):
        assert expected in rules, (expected, rules)

    # hedges and modality must never be flagged
    for clean in ("Возможно, запрос завершился ошибкой.",
                  "Причина может быть в тайм-ауте.",
                  "Вероятно, клиент устарел.",
                  "Следует повторить запрос.",
                  "Рекомендуется проверить версию клиента.",
                  "Сервис мог не ответить."):
        assert lint(clean)[0] == [], (clean, lint(clean)[0])

    # ГОСТ examples: the source column is flagged
    assert "passive-voice" in _rules(
        "Работа выполняется пользователем в соответствии с правилами.")
    assert "participle" in _rules(
        "Опознавательные знаки, расположенные на самолёте, бывают двух видов.")
    assert "participle" in _rules(
        "Переводчик, выполнивший перевод, исправляет ошибки.")
    assert "participle" in _rules("Рукава, поставляющиеся партиями, хранят отдельно.")
    assert "gerund" in _rules("Клипсу выбирают, учитывая размер трубы.")
    assert "nominalization" in _rules(
        "Осуществляют периодический контроль параметров.")
    assert "nominalization" in _rules("Произведите замену фильтра.")
    assert "nominalization" not in _rules("Выполните требования инструкции.")

    # participles before the noun and adjectives after a comma are not phrases
    assert "participle" not in _rules("Откройте настроенный сервер.")
    assert "participle" not in _rules("Затем, вышестоящему агенту передайте ответ.")
    assert "participle" not in _rules("Укажите путь, следующий шаг и версию.")
    assert "participle" not in _rules("Модуль, данный в примере, устарел.")
    assert "participle" not in _rules("Работа с системой, системой управления.")
    assert "participle" not in _rules("Ждите пять минут, минутой позже повторите.")

    # gerunds: suffix-only forms anywhere, ambiguous forms only after a comma
    assert "gerund" in _rules("Проверив ответ, агент пишет отчёт.")
    assert "gerund" in _rules("Агент пишет отчёт, используя шаблон.")
    assert "gerund" not in _rules("Откройте архив.")
    assert "gerund" not in _rules("Укажите состав, архив и отзыв.")
    assert "gerund" not in _rules("Это новая идея.")

    # reflexive verbs that are not passive
    assert "passive-voice" not in _rules("Файл находится в каталоге.")
    assert "passive-voice" not in _rules("Клиент подключается к серверу.")
    assert "passive-voice" in _rules("Файл создаётся при запуске.")
    assert "passive-voice" in _rules("Отчёт будет успешно отправлен.")

    # imperative: singular flagged, plural not
    assert "imperative-singular" in _rules("Удали файл.")
    assert "imperative-singular" in _rules("Проверь конфигурацию.")
    assert "imperative-singular" in _rules("Не используй кэш.")
    assert "imperative-singular" in _rules("- Открой файл.")
    assert "imperative-singular" not in _rules("Проверьте конфигурацию. Удалите файл.")
    assert "imperative-singular" not in _rules("Случай редкий. Запись создана.")
    assert "imperative-singular" not in _rules("Теперь откройте файл.")

    # infinitive instructions
    assert "infinitive-instruction" in _rules("Необходимо открыть файл.")
    assert "infinitive-instruction" in _rules("1. Открыть файл.\n2. Прочитать строку.")
    assert "infinitive-instruction" not in _rules("1. Путь к файлу.\n2. Область памяти.")
    assert "infinitive-instruction" not in _rules("Рекомендуется:\n\n- использовать глаголы;\n- исключать предлоги.")
    assert "infinitive-instruction" not in _rules("Открыть файл можно двумя способами.")

    # semicolon: clause join flagged, list-item ending allowed
    assert "semicolon" in _rules("Файл открыт; строка прочитана.")
    assert "semicolon" not in _rules("- первый пункт;\n- второй пункт;\n- третий пункт.")
    assert "semicolon" not in _rules("- первый пункт, который\n  продолжается;\n- второй.")
    assert "semicolon" in _rules("- первый; второй пункт.")
    assert "semicolon" not in _rules("а) первый пункт;\nб) второй пункт;\nв) третий пункт.")

    # jargon, with legitimate look-alikes untouched
    assert _rules("Задеплойте фичу и пофиксите баг.").count("jargon") == 4
    for word in ("префикс", "зафиксируйте", "фиксация", "релизная ветка", "тестирование",
                 "таскать", "багаж", "чек", "пушка", "кейсовый"):
        assert "jargon" not in _rules(f"Проверьте {word}."), word

    # noun chain
    assert "noun-chain" in _rules("Выполните проверку состояния подключения клиента.")
    assert "noun-chain" not in _rules("Проверьте, подключён ли клиент.")

    # ё
    assert "yo-ambiguity" in _rules("Все готово.")
    assert "yo-ambiguity" not in _rules("Всё готово.")
    assert "yo-ambiguity" not in _rules("Все его файлы на месте.")

    # abbreviations: expanded once, alphanumeric ids, allowlist
    assert "undefined-abbreviation" in _rules("Обновите ТБ.")
    assert "undefined-abbreviation" not in _rules(
        "Обновите терминологическую базу (ТБ). Затем сверьте ТБ.")
    assert "undefined-abbreviation" not in _rules("- ТБ — терминологическая база.\n\nОбновите ТБ.")
    assert "undefined-abbreviation" not in _rules("Батарея 15-СЦС-45 хранится сухой.")
    assert "undefined-abbreviation" not in _rules("ВАЖНО: проверьте ГОСТ.")

    # synonym rotation: second member flagged, first named as the keeper
    findings = lint("Проверьте конфигурацию. Затем верифицируйте вывод. Верифицируйте дважды.")[0]
    rot = [f for f in findings if f["rule"] == "synonym-rotation"]
    assert len(rot) == 1 and "«верифицировать» and «проверить»" in rot[0]["message"], rot
    assert "synonym-rotation" not in _rules("Проверьте конфигурацию. Проверьте вывод.")
    # «удалённый» (remote) and «сотрудник» are not members of the delete group
    assert "synonym-rotation" not in _rules("Подключитесь к удалённому серверу. Сотрите кэш.")
    assert "synonym-rotation" not in _rules("Удалите файл. Сотрудник проверит отчёт.")
    assert "synonym-rotation" in _rules("Удалите файл. Сотрите кэш.")
    assert "synonym-rotation" in _rules("Откройте каталог. Создайте папку.")

    # dangling conjunction in list items
    findings = lint("- Задайте цель и\n* Запишите результат ИЛИ  \n+ Закройте панель\n"
                    "1. Запустите задачу а также\n2) Остановите задачу либо")[0]
    dangling = [f for f in findings if f["rule"] == "dangling-conjunction"]
    assert [f["line"] for f in dangling] == [1, 2, 4, 5], dangling
    assert all(f["level"] == HARD for f in dangling), dangling
    assert "dangling-conjunction" not in _rules("  - Задайте цель и\n    запишите результат.")
    assert "dangling-conjunction" not in _rules("> - Задайте цель и\n> - Запишите итог или")
    assert "dangling-conjunction" not in _rules("~~~\n- код и\n~~~")
    assert "dangling-conjunction" not in _rules("- Используйте `и` как метку")
    assert "dangling-conjunction" not in _rules("Процесс включает шаги и")

    # sentence length with the ГОСТ counting rules
    twenty = " ".join(["слово"] * 20)
    assert "long-sentence" not in _rules(twenty + ".")
    assert "long-sentence" in _rules(twenty + " лишнее.")
    assert "long-sentence" not in _rules(twenty + " лишнее.", max_words=21)
    # bracketed text is a separate sentence
    assert "long-sentence" not in _rules(f"Тут ({twenty}) конец.")
    assert "long-sentence" in _rules(f"Тут ({twenty} лишнее) конец.")
    # quoted text, numbers, ids, and code spans count as one word
    nineteen = " ".join(["слово"] * 19)
    assert "long-sentence" not in _rules(f"{nineteen} «очень длинная цитата из многих слов».")
    assert "long-sentence" not in _rules(f"{nineteen} 1 000 000.")
    assert "long-sentence" not in _rules(f"{nineteen} `make all install`.")
    assert "long-sentence" not in _rules(f"{nineteen} — 15-СЦС-45.")
    # abbreviations and initials do not end a sentence; «т. д.» before a capital does
    assert "long-sentence" in _rules(f"См. рис. 1 и {twenty}.")
    assert "long-sentence" in _rules(f"Пункт п. 8.2 {twenty}.")
    assert "long-sentence" not in _rules(f"Файлы, логи и т. д. Затем {nineteen}.")
    assert "long-sentence" not in _rules(f"Автор А. С. Пушкин. {nineteen}.")
    # a sentence wrapped across lines is counted once, at its start
    findings = lint(f"Вступление.\nТут {twenty}\nхвост строки.")[0]
    long_sentences = [f for f in findings if f["rule"] == "long-sentence"]
    assert [(f["line"], f["col"]) for f in long_sentences] == [(2, 1)], long_sentences
    # list markers and heading markers are not words
    assert "long-sentence" not in _rules(f"- {twenty}.")
    assert "long-sentence" not in _rules(f"## {twenty}")
    # blank lines, headings, rules, list items, and quotes end a prose block
    for sep in ("\n\n", "\n# Заголовок\n", "\n---\n", "\n- ", "\n> "):
        assert "long-sentence" not in _rules(f"Первая {nineteen}{sep}Вторая {nineteen}."), sep
    # Markdown table cells are separate blocks
    cell = " ".join(["слово"] * 19) + "."
    assert "long-sentence" not in _rules(f"| Метка | Текст |\n| --- | --- |\n| Да | {cell} |")
    assert "long-sentence" in _rules(f"| Метка | Текст |\n| --- | --- |\n| Да | {twenty} ещё. |")

    # paragraph length
    assert "long-paragraph" in _rules(" ".join(["Короткое предложение."] * 7))
    assert "long-paragraph" not in _rules(" ".join(["Короткое предложение."] * 6))

    # code blocks are skipped, inline code is masked with true columns
    assert lint("```\nx = a; y = b\n```")[0] == []
    findings = lint("Запустите `make all`, затем задеплойте узел.")[0]
    jargon = [f for f in findings if f["rule"] == "jargon"]
    assert len(jargon) == 1 and jargon[0]["col"] == 29, jargon

    # a long block stays linear
    assert "long-sentence" not in _rules("Агент прочитал журнал.\n" * 20000)

    # flags may appear between file paths
    with tempfile.TemporaryDirectory() as tmp:
        paths = [os.path.join(tmp, name) for name in ("a.md", "b.md")]
        for path in paths:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("Короткая строка здесь.\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            assert main([paths[0], "--json", paths[1]]) == 0
        assert json.loads(out.getvalue())["words"] == 6, out.getvalue()
    # command-line parsing rejects typos and bad values
    for bad_args in (["--basline", "3"], ["--baseline"], ["--baseline", "x"],
                     ["--baseline", "-1"], ["--disable", "passive"], ["--base", "3"],
                     ["--max-words", "0"]):
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                main(bad_args)
        except SystemExit as e:
            assert e.code == 2, (bad_args, e.code)
        else:
            raise AssertionError(bad_args)
    assert _rule_list("passive-voice,gerund") == {"passive-voice", "gerund"}
    print("selftest OK")


# --- Command line -----------------------------------------------------------

RULE_IDS = {rule_id for rule_id, *_ in RULES} | {
    "long-sentence", "long-paragraph", "synonym-rotation", "dangling-conjunction",
    "imperative-singular", "infinitive-instruction", "undefined-abbreviation"}


def _rule_list(value):
    rules = {r for r in value.split(",") if r}
    unknown = rules - RULE_IDS
    if unknown:
        raise argparse.ArgumentTypeError(
            f"unknown rule(s): {', '.join(sorted(unknown))}. "
            f"Known rules: {', '.join(sorted(RULE_IDS))}")
    return rules


def _int_at_least(minimum):
    def parse(value):
        try:
            n = int(value)
        except ValueError:
            n = minimum - 1
        if n < minimum:
            raise argparse.ArgumentTypeError(
                f"expected an integer >= {minimum}, got {value!r}")
        return n
    return parse


def main(argv):
    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(AttributeError, ValueError):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        prog="utr-lint.py", allow_abbrev=False,
        description="Deterministic linter for the structural УТР rules "
                    "(ГОСТ Р 58049-2017, 8.2). Reads stdin when no FILE is given.")
    parser.add_argument("paths", nargs="*", metavar="FILE")
    parser.add_argument("--json", action="store_true", help="print findings as JSON")
    parser.add_argument("--baseline", type=_int_at_least(0), default=0, metavar="N",
                        help="pass unless hard violations exceed N (default 0)")
    parser.add_argument("--max-words", type=_int_at_least(1), default=MAX_WORDS,
                        metavar="N", help=f"sentence cap (default {MAX_WORDS})")
    parser.add_argument("--disable", type=_rule_list, default=set(), metavar="RULES",
                        help="comma-separated rule IDs to silence")
    parser.add_argument("--selftest", action="store_true", help="run the built-in tests")
    # intermixed parsing keeps flags valid between file paths
    args = parser.parse_intermixed_args(argv)
    if args.selftest:
        selftest()
        return 0

    findings, words_total = [], 0
    if args.paths:
        for p in args.paths:
            try:
                with open(p, encoding="utf-8-sig") as fh:
                    text = fh.read()
            except OSError as e:
                parser.error(f"cannot read {p}: {e.strerror}")
            f, w = lint(text, filename=p, max_words=args.max_words)
            findings.extend(f)
            words_total += w
    else:
        text = sys.stdin.buffer.read().decode("utf-8-sig", errors="replace")
        findings, words_total = lint(text, max_words=args.max_words)

    findings = [f for f in findings if f["rule"] not in args.disable]
    hard_count = sum(1 for f in findings if f["level"] == HARD)
    report(findings, words_total, args.json, hard_count, args.baseline)
    return 1 if hard_count > args.baseline else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
