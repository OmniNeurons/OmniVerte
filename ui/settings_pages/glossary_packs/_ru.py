# file: ui/settings_pages/glossary_packs/_ru.py

"""Russian pack content. See the package docstring for the rules this data obeys.

Russian replacements normalize *writing* — case and hyphenation the recogniser
gets inconsistent ("экг" -> "ЭКГ", "форс мажор" -> "форс-мажор"). They never
translate: a Russian doctor says and writes "анамнез", and mapping it to
"anamnesis" would rewrite the note rather than fix a mishearing.
"""

from __future__ import annotations

from ._types import PackContent

LOCALE = "ru"

PACKS: dict[str, PackContent] = {
    "legal": PackContent(
        terms=[
            # Only what speech recognition genuinely gets wrong: rare terms of
            # art, abbreviations. Everyday legal words (договор, суд, иск,
            # доверенность) are left out — the recognizer already knows them,
            # and every term spends a slot of a capped bias list (ElevenLabs: 50).
            # Процесс
            "подсудность", "подведомственность", "третейский суд",
            "обеспечительные меры", "преюдиция",
            # Договорное
            "акцепт", "цессия", "новация", "отступное",
            # Корпоративное
            "аффилированное лицо",
            # Кодексы и реквизиты. The codes are here because the replacement
            # map below produces them: a canonical the term lists never declare
            # is unreachable for the ASR-bias and LLM layers, which only ever
            # see the terms.
            "ГК РФ", "АПК РФ", "ГПК РФ", "ЕГРЮЛ", "ОГРН", "КПП",
        ],
        # Case/hyphenation normalization only — never a translation.
        replacements=[
            ("егрюл", "ЕГРЮЛ"),
            ("огрн", "ОГРН"),
            ("кпп", "КПП"),
            ("гк рф", "ГК РФ"),
            ("апк рф", "АПК РФ"),
            ("гпк рф", "ГПК РФ"),
        ],
        note="Терминология РФ: ГК, АПК, ГПК.",
    ),
    "medical": PackContent(
        terms=[
            # Only specialist vocabulary and abbreviations; everyday words
            # (давление, температура, анализ крови, боль) are left out — the
            # recognizer already knows them, and the bias list is capped.
            # Анамнез / осмотр
            "анамнез", "пальпация", "перкуссия", "аускультация", "патогенез",
            "эпикриз",
            # Симптомы / находки
            "цианоз", "гиперемия", "гематурия",
            "кровохарканье", "миалгия",
            "субфебрильная температура",
            # Исследования. The two full names are here because the
            # replacement map below produces them ("оак", "оам").
            "ЭКГ", "ЭЭГ",
            "общий анализ крови", "общий анализ мочи", "ФГДС", "ЭхоКГ",
            # План
            "титровать дозу", "перорально",
            # Анатомия
            "проксимальный", "дистальный", "латеральный", "медиальный",
        ],
        replacements=[
            ("экг", "ЭКГ"),
            ("ээг", "ЭЭГ"),
            ("фгдс", "ФГДС"),
            ("эхокг", "ЭхоКГ"),
            ("оак", "общий анализ крови"),
            ("оам", "общий анализ мочи"),
        ],
    ),
    "finance": PackContent(
        terms=[
            # Only borrowings, abbreviations and hyphenated forms; everyday
            # words (бюджет, прибыль, налог, выручка, баланс) are left out —
            # the recognizer already knows them, and the bias list is capped.
            # Показатели
            "маржинальность", "оборачиваемость",
            "ставка дисконтирования", "EBITDA", "CAPEX", "OPEX",
            # Сделки / капитал
            "вестинг", "эскроу", "хеджирование",
            # Налоги / регулирование
            "УСН", "ОСНО", "МСФО", "РСБУ",
        ],
        replacements=[
            ("эбитда", "EBITDA"),
            ("кэпэкс", "CAPEX"),
            ("опекс", "OPEX"),
            ("усн", "УСН"),
            ("осно", "ОСНО"),
            ("мсфо", "МСФО"),
            ("рсбу", "РСБУ"),
        ],
        note="Налоговые термины РФ: УСН, ОСНО, РСБУ.",
    ),
    "sales": PackContent(
        terms=[
            # Only jargon and abbreviations; everyday words (клиент, сделка,
            # скидка, звонок, встреча) are left out — the recognizer already
            # knows them, and the bias list is capped.
            # Воронка
            "квалифицированный лид",
            # Работа с клиентом
            "теплый лид", "дожим сделки",
            # Термины
            "УТП", "ЛПР",
        ],
        replacements=[
            ("утп", "УТП"),
            ("лпр", "ЛПР"),
        ],
    ),
}
