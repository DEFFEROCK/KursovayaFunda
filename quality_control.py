import ast
import json
import re

# ==========================================
# LABEXPERT | GRAPE TEAM
# QUALITY CONTROL | V1.6
# ==========================================

GRADE_MAP = {
    "COMPLETE": 5,
    "MINOR": 4,
    "PARTIAL": 3,
    "FAILED": 2,
    "UNKNOWN": None
}

STATUS_DESCRIPTIONS = {
    "COMPLETE": "Все обязательные требования выполнены.",
    "MINOR": "Основная задача выполнена с небольшими недостатками.",
    "PARTIAL": "Основная задача выполнена частично.",
    "FAILED": "Основное требование задания не выполнено.",
    "UNKNOWN": "Недостаточно информации для оценки."
}


def normalize_status(status):

    if not isinstance(status, str):
        return "UNKNOWN"

    status = status.strip().upper()

    if status not in GRADE_MAP:
        return "UNKNOWN"

    return status


def calculate_grade(status):

    status = normalize_status(status)

    return GRADE_MAP[status]


def parse_agent_json(raw_response):

    if not isinstance(raw_response, str):
        raise ValueError("Ответ агента должен быть строкой.")

    text = raw_response.strip()

    if text.startswith("```"):

        lines = text.splitlines()

        if lines[-1].strip() == "```":
            text = "\n".join(lines[1:-1]).strip()

    def reject_duplicate_keys(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError(f"Дублирующийся ключ JSON: {key}.")
            obj[key] = value
        return obj

    result = json.loads(text, object_pairs_hook=reject_duplicate_keys)

    if not isinstance(result, dict):
        raise ValueError("Ожидался JSON-объект.")

    return result


def calculate_custom_grade(criteria):

    if not isinstance(criteria, list) or not criteria:
        return None

    earned_total = 0
    maximum_total = 0

    for criterion in criteria:

        if not isinstance(criterion, dict):
            return None

        name = criterion.get("name")
        earned = criterion.get("earned")
        maximum = criterion.get("maximum")

        if not isinstance(name, str) or not name.strip():
            return None

        if type(earned) is not int:
            return None

        if type(maximum) is not int:
            return None

        if maximum <= 0:
            return None

        if not 0 <= earned <= maximum:
            return None

        earned_total += earned
        maximum_total += maximum

    return f"{earned_total}/{maximum_total}"


RUBRIC_HEADING = re.compile(
    r"^(?:#{1,6}\s*)?(?:критерии(?:\s+(?:оценивания|преподавателя))?|шкала(?:\s+оценивания)?|"
    r"распределение\s+баллов)\s*:?\s*$", re.IGNORECASE
)
SECTION_HEADING = re.compile(
    r"^(?:#{1,6}\s+\S|(?:условие|задание|реализация|исходный код|код|"
    r"примеры?(?:\s+\w+){0,4}|ограничения|входные данные|выходные данные)\s*:?\s*$)",
    re.IGNORECASE,
)
EXAMPLE_HEADING = re.compile(r"^(?:#{1,6}\s*)?примеры?\b", re.IGNORECASE)
TOTAL_LINE = re.compile(
    r"^(?:максимум|максимальный\s+балл|всего|общий\s+максимум|суммарно)\b"
    r"\s*[:—–-]?\s*(.*)$", re.IGNORECASE,
)
POINTS = r"балл(?:а|ов)?"
POINT_SIGNAL = re.compile(rf"(?<!\w)[+-]?\d+(?:[.,]\d+)?\s*{POINTS}\b", re.IGNORECASE)
WEIGHT = r"[+-]?\d{1,9}(?:[.,]\d+)?"
WEIGHT_LINE = re.compile(rf"({WEIGHT})(?:\s+{POINTS})?\.?$", re.IGNORECASE)
ITEM = re.compile(
    rf"(?P<name>.+?)\s*(?:[:—–]|\s-\s)\s*(?P<weight>{WEIGHT})"
    rf"(?:\s+{POINTS})?\.?$", re.IGNORECASE,
)
COMPACT_ITEM = re.compile(rf"(?P<name>[^\W\d_][^\d,;:]*?)\s+(?P<weight>{WEIGHT})$")
POINTS_FOR_ITEM = re.compile(
    rf"(?P<weight>{WEIGHT})\s+{POINTS}\s+за\s+(?P<name>.+?)\.?$",
    re.IGNORECASE | re.DOTALL,
)
RUBRIC_REQUEST = re.compile(
    r"\b(?:оцени(?:те)?|переоцени(?:те)?|поставь\s+оценку|выставь\s+оценку)\b",
    re.IGNORECASE,
)
RUBRIC_MENTION = re.compile(
    r"\b(?:(?:по|согласно)\s+(?:(?!не\b)[а-яё-]+\s+){0,3}(?:критериям|шкале)|"
    r"в\s+соответствии\s+с\s+(?:(?!не\b)[а-яё-]+\s+){0,3}(?:критериями|шкалой)|"
    r"(?:критерии|шкала)\s+(?:во?\s+(?:вложении|файле|приложении)|"
    r"из\s+(?:вложения|файла|приложения)))\b",
    re.IGNORECASE,
)
RUBRIC_USE = re.compile(
    r"\b(?:оцен\w*|балл\w*|провер\w*|используй\w*|примен\w*|учти\w*|руководствуй\w*)\b",
    re.IGNORECASE,
)
RUBRIC_LOCATION = re.compile(
    r"\b(?:(?:из|во?|на)\s+(?:приложен\w*|вложени\w*|файл\w*)"
    r"|приложенн\w*\s+к\s+задани\w*)\b", re.IGNORECASE
)
CODE_LINE_START = re.compile(r"^[A-Za-z_][\w.]*\s*(?:\(|=(?!=))")
UNSUPPORTED_RULE = re.compile(
    r"\b(?:штраф\w*|вычет\w*|вычита\w*|бонус\w*|порог\w*|"
    r"не\s+менее|не\s+более|при\s+условии|если|до\s+\d+)\b", re.IGNORECASE
)
CODE_FILE = re.compile(r"\.(?:py|pyw|c|cc|cpp|cxx|h|hh|hpp|hxx|ipynb)$", re.IGNORECASE)
GITHUB_RUBRIC_FILE = re.compile(
    r"(?:^|[/_. -])(?:criteria|rubric|grading|assignment|task|критерии|задание)"
    r"(?:$|[/_. -])", re.IGNORECASE
)
FENCE_LINE = re.compile(r"^\s*(?:\x60{3,}|~{3,})")
LIST_MARKER = re.compile(r"^(?:[-*+]\s+|\d+[.)]\s+)")


def withheld(code, message):
    return {"code": code, "message": message}


def rubric_result(state="none", *, criteria=(), reason=None):
    return {"state": state, "criteria": list(criteria), "reason": reason}


def read_ref(ref, sources):
    if ref is None:
        return None
    source = sources.get(ref["source_id"])
    if source and ref["quote"].strip() and ref["quote"] in source["text"]:
        return source
    return None


def rubric_lines(content):
    lines = []
    fence = None
    for raw in content.splitlines():
        marker = FENCE_LINE.match(raw)
        if marker:
            symbol = marker.group().strip()[0]
            if fence is None:
                fence = symbol
                lines.append(None)
            elif symbol == fence:
                fence = None
            continue
        if fence is None:
            lines.append(raw.strip())
    return lines


def compact_items(line):
    parts = re.split(r",\s+|;\s*", line)
    if len(parts) < 2:
        return []
    matches = [COMPACT_ITEM.fullmatch(part.strip()) for part in parts]
    return matches if all(matches) else []


def parse_rubric_source(source_id, source, request, focus=None):
    if CODE_FILE.search(source["name"]):
        return rubric_result()
    lines = rubric_lines(source["text"])
    explicitly_named = (
        GITHUB_RUBRIC_FILE.search(source["name"])
        or source["name"] in request["text"]
    )
    scoped_only = source["origin"] in ("github", "previous_github") and not explicitly_named
    allow_compact = source["origin"] in ("request", "previous_request") and bool(
        RUBRIC_REQUEST.search(request["text"])
    )
    focuses = set(rubric_lines(focus)) - {"", None} if focus else set()
    groups = []
    standalone = []
    active = None
    example = False
    for index, line in enumerate(lines):
        if line is None:
            if active is not None:
                active.append(None)
            continue
        if RUBRIC_HEADING.fullmatch(line):
            active = []
            groups.append((active, index))
            example = False
            continue
        if SECTION_HEADING.match(line):
            active = None
            example = bool(EXAMPLE_HEADING.match(line))
            continue
        if not line:
            continue
        if active is not None:
            if (active and active[-1] and POINTS_FOR_ITEM.fullmatch(active[-1])
                    and not active[-1].endswith(".") and re.match(r"^и\s", line)
                    and not POINT_SIGNAL.search(line)):
                active[-1] += "\n" + line
            else:
                active.append(line)
        elif not scoped_only and not example:
            plain = LIST_MARKER.sub("", line)
            if TOTAL_LINE.match(plain) or POINT_SIGNAL.search(plain) or (
                allow_compact and compact_items(plain)
            ):
                standalone.append(line)
            elif any(fragment in plain for fragment in focuses):
                # A source-backed signal is safe to withhold on even if it
                # cannot be parsed. It cannot supply a list of point weights.
                return rubric_result("unresolved", reason=withheld(
                    "rubric_format", "Подтвердите полный список критериев с целыми баллами."
                ))

    if standalone:
        groups.append((standalone, None))
    if not groups:
        return rubric_result()

    results = []
    for rows, heading_index in groups:
        if source["coverage"] != "full" and (
            heading_index is None or not any(
                line is not None and (SECTION_HEADING.match(line) or RUBRIC_HEADING.fullmatch(line))
                for line in lines[heading_index + 1:]
            )
        ):
            return rubric_result("unresolved", reason=withheld(
                "rubric_truncated", f"Шкала в материале «{source['name']}» доступна частично."
            ))
        items = []
        totals = set()
        for row in rows:
            if row is None or UNSUPPORTED_RULE.search(row):
                return invalid_rubric_row(row)
            plain = LIST_MARKER.sub("", row)
            total = TOTAL_LINE.match(plain)
            if total:
                match = WEIGHT_LINE.fullmatch(total[1])
                if not match or not match[1].isdigit() or int(match[1]) <= 0:
                    return invalid_rubric_row(row)
                totals.add(int(match[1]))
                continue
            matches = compact_items(plain)
            if not matches:
                item = ITEM.fullmatch(plain) or POINTS_FOR_ITEM.fullmatch(plain)
                matches = [item] if item else []
            if not matches:
                return invalid_rubric_row(row)
            for match in matches:
                weight = match["weight"]
                if not weight.isdigit() or int(weight) <= 0:
                    return invalid_rubric_row(row)
                items.append({
                    "name": " ".join(match["name"].split()),
                    "maximum": int(weight),
                    "source_ref": {"source_id": source_id, "quote": row},
                })

        if len(totals) > 1:
            declared = ", ".join(map(str, sorted(totals)))
            return rubric_result("unresolved", reason=withheld(
                "rubric_maxima", f"В шкале указаны разные максимумы: {declared}."
            ))
        if totals and items:
            declared = next(iter(totals))
            actual = sum(item["maximum"] for item in items)
            if declared != actual:
                return rubric_result("unresolved", reason=withheld(
                    "rubric_maximum",
                    f"Заявленный максимум — {declared}, сумма весов критериев — {actual}.",
                ))
        names = [" ".join(item["name"].casefold().split()) for item in items]
        if not items or len(items) > 12 or len(set(names)) != len(names):
            return invalid_rubric_row(None)
        for index, item in enumerate(items, 1):
            item["id"] = f"C{index}"
        results.append(rubric_result("valid", criteria=items))
    return merge_rubrics(results)


def invalid_rubric_row(row):
    detail = f" Строка «{row[:160]}»." if row else ""
    return rubric_result("unresolved", reason=withheld(
        "rubric_format",
        "Нужен полный список уникальных критериев с положительными целыми весами." + detail,
    ))


def merge_rubrics(results):
    valid = None
    for result in results:
        if result["state"] == "unresolved":
            return result
        if result["state"] == "valid":
            if valid is not None:
                old = {item["name"].casefold(): item["maximum"] for item in valid["criteria"]}
                new = {item["name"].casefold(): item["maximum"] for item in result["criteria"]}
                if old != new:
                    return rubric_result("unresolved", reason=withheld(
                        "rubric_conflict", "Найдено несколько различных шкал. Уточните действующую."
                    ))
            else:
                valid = result
    return valid or rubric_result()


def resolve_rubric(sources, *, lookup_history=False):
    request = sources["S1"]
    current = merge_rubrics(
        parse_rubric_source(source_id, source, request)
        for source_id, source in sources.items()
        if source["origin"] in ("request", "attachment", "github")
    )
    if current["state"] != "none":
        return current
    if lookup_history:
        candidates = {}
        for source_id, source in sources.items():
            if source["origin"] in ("previous_request", "previous_attachment", "previous_github"):
                candidates.setdefault(source["group"], []).append(
                    parse_rubric_source(source_id, source, request)
                )
        available = [merge_rubrics(values) for values in candidates.values()]
        available = [result for result in available if result["state"] != "none"]
        if len(available) == 1:
            return available[0]
        return rubric_result("unresolved", reason=withheld(
            "rubric_history", "Уточните, какая предыдущая шкала действует, или приложите её целиком."
        ))
    for line in rubric_lines(request["text"]):
        if (
            line and not CODE_LINE_START.match(line) and RUBRIC_MENTION.search(line)
            and (RUBRIC_USE.search(line) or RUBRIC_LOCATION.search(line))
        ):
            return rubric_result("unresolved", reason=withheld(
                "rubric_unavailable", "Критерии указаны в запросе, но полный список баллов недоступен."
            ))
    return current


def verify_rubric_reference(rubric, ref, sources, *, late=False):
    source = read_ref(ref, sources)
    if rubric["state"] == "unresolved" or source is None or source["origin"] not in (
        "request", "attachment", "github"
    ):
        return rubric
    discovered = parse_rubric_source(ref["source_id"], source, sources["S1"], ref["quote"])
    if rubric["state"] == "valid":
        return merge_rubrics((rubric, discovered))
    if late and discovered["state"] == "valid":
        return rubric_result("unresolved", criteria=discovered["criteria"], reason=withheld(
            "rubric_discovered_late", "Шкала обнаружилась на последнем этапе. Повторите проверку."
        ))
    return discovered



CODE_FRAGMENT = re.compile(
    r"(?m)(?:^\s*(?:\#\s*include\b|(?:from|import|using|return)\s+\w)"
    r"|\b(?:class|struct|def|return)\s+\w+|\bstd::\w+"
    r"|\b[A-Za-z_]\w*\s*(?::\s*\w+\s*)?(?:[+\-*/%]?=(?!=))"
    r"|(?:^|[^\w])[^.\W\d]\w*(?:(?:\.|::)\w+)*\s*\([^;\n]*\)"
    r"|(?:^\s*|\b)(?:int|double|float|char|bool|void|auto)\s+\w+"
    r"|(?:<<|>>)\s*\w+)"
)
CODE_STRING = (
    r"(?P<string>'''[\s\S]*?(?:'''|\Z)|\x22{3}[\s\S]*?(?:\x22{3}|\Z)|"
    r"\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*')"
)
PYTHON_TOKEN = re.compile(CODE_STRING + r"|(?P<pycomment>\#[^\n]*)")
C_TOKEN = re.compile(CODE_STRING + r"|(?P<ccomment>/\*[\s\S]*?(?:\*/|\Z)|//[^\n]*)")
MIXED_CODE_TOKEN = re.compile(
    CODE_STRING + r"|(?P<ccomment>/\*[\s\S]*?(?:\*/|\Z))"
    r"|(?P<slash>//[^\r\n]*)|(?P<pycomment>\#[^\n]*)"
)
C_STATEMENT_PREFIX = re.compile(
    r"[;{}]\s*$|\b(?:int|double|float|bool|char|void|auto|size_t)\s+[*&\s]*\w+"
    r"|\bstd::|\b(?:cout|cerr|cin)\s*(?:<<|>>)"
)
C_SOURCE = re.compile(r"\.(?:c|cc|cpp|cxx|h|hh|hpp|hxx)$", re.IGNORECASE)
PYTHON_SOURCE = re.compile(r"\.(?:py|pyw)$", re.IGNORECASE)
C_INCLUDE = re.compile(r"\#\s*(?:include|define|ifn?def|endif|pragma)\b")
DEFINITION = re.compile(
    r"\b(?:def|class|struct)\s+([A-Za-z_]\w*)(?=[\s(:{])"
    r"|\b[A-Za-z_]\w*(?:\s*[*&])?\s+([A-Za-z_]\w*)\s*\([^;{}]*\)\s*\{"
)
REVIEW_ONLY = re.compile(
    r"^(?:проверь(?:те)?|перепроверь(?:те)?|оцени(?:те)?|переоцени(?:те)?|"
    r"поставь(?:те)? оценку|проанализируй(?:те)?)"
    r"(?:\s+(?:эту|мою|лабораторную|готовую|работу|код|пожалуйста|"
    r"решение|файл|снова|заново|как раньше))*[!?.\s]*$",
    re.IGNORECASE,
)
TASK_UNAVAILABLE = re.compile(
    r"^(?:(?:услови\w*|задани\w*)\b[^.!?\n]{0,55}\b"
    r"(?:отсутствует|не\s+(?:указан\w*|предоставлен\w*|приложен\w*|известн\w*))"
    r"|(?:нет|не\s+приложено)\s+(?:условия|задания))[\s.!?]*$",
    re.IGNORECASE,
)
GRADE_REQUEST_ONLY = re.compile(
    r"^(?:(?:проверь|оцени|перепроверь|переоцени|проанализируй)(?:те)?\s+"
    r"(?:(?:эту|мою|готовую)\s+)?(?:лабораторную(?:\s+работу)?|работу|код|решение|файл)"
    r"(?:\s+и\s+)?\s*)?(?:выставь|поставь)(?:те)?\s+"
    r"(?:предварительную\s+)?оценку[\s.!?]*$",
    re.IGNORECASE,
)
README_NAME = re.compile(r"(?:^|[/\\])readme(?:\.[^/\\]+)?$", re.IGNORECASE)
README_AS_TASK = re.compile(
    r"\b(?:условие(?:\s+(?:задания|работы|лабораторной работы))?|задание)\s*"
    r"(?:[:—–-]\s*|(?:находится|содержится|описано|приведено|указано)\s+)?"
    r"(?:в\s+|\s*см\.\s*)readme\b|"
    r"\breadme(?:\.[a-z]+)?\s*(?:[—–-]|(?:содержит|является|это)\s+)\s*"
    r"(?:официальн\w+\s+)?(?:услови\w*|задани\w*)",
    re.IGNORECASE,
)
FINDING_LABELS = {
    "main_blocker": "Критическая ошибка в основной операции",
    "main_subset": "Ошибка на части допустимых входов",
    "minor": "Незначительное нарушение обязательного требования",
    "optional": "Необязательное улучшение",
    "outside_domain": "Случай за пределами допустимых входов",
}
SUPPLEMENTARY_MATERIAL = re.compile(
    r"\b(?:комментари\w*|пример\w*|тест\w*|границ\w*|диапазон\w*|формат\w*|"
    r"ограничени\w*|уточнени\w*|документаци\w*)\b",
    re.IGNORECASE,
)
MISSING_TASK_CLAIM = re.compile(
    r"(?i)(?:\b(?:нет|отсутств\w*|не\s+(?:был[оиа]\s+)?"
    r"(?:предоставл\w*|указан\w*|сформулирован\w*|описан\w*))\b"
    r".{0,60}\b(?:услови\w*|задани\w*)"
    r"|\b(?:услови\w*|задани\w*)\b.{0,60}\b(?:отсутств\w*|"
    r"не\s+(?:предоставл\w*|указан\w*|сформулирован\w*|описан\w*)))"
)
DEPENDENCY_TARGET = re.compile(
    r"\b(?:определени\w*|реализаци\w*|функци\w*|метод\w*|класс\w*|"
    r"модул\w*|файл\w*|тип\w*)\s+(?:['\"«\x60])?"
    r"([A-Za-z_]\w*(?:[./]\w+)*)", re.IGNORECASE
)
NONEMPTY_DOMAIN = re.compile(
    r"\b(?:непуст\w*|хотя бы\s+(?:один|одна|1)\s+(?:элемент\w*|значени\w*|числ\w*)|"
    r"не\s+менее\s+(?:одного|1)\s+(?:элемент\w*|значени\w*|числ\w*))\b|"
    r"\b(?:n|len\s*\([^)]*\))\s*(?:>=\s*1|>\s*0)\b", re.IGNORECASE
)
EMPTY_INPUT = re.compile(
    r"^\s*(?:[\x60\"']*\s*(?:\[\s*\]|\(\s*\)|\{\s*\}|\"\s*\"|'\s*')"
    r"\s*[\x60\"'.]*(?:\s+.*)?|"
    r"[\w.]+\s*=\s*(?:\[\s*\]|\(\s*\)|\{\s*\})\s*[.]?|"
    r"(?:пуст(?:ой|ая|ое|ые|ого|ую)\s+(?:список|списка|строк\w*|массив\w*|"
    r"вектор\w*|коллекци\w*|последовательност\w*)))",
    re.IGNORECASE,
)
EMPTY_STRING = re.compile(r"^\s*(?:[\x60]*[\"']\s*[\"']|пуст\w+\s+строк\w*)", re.IGNORECASE)
NONEMPTY_STRING = re.compile(r"\bнепуст\w*\s+строк\w*|\bстрок\w*\s+не\s+пуст\w*", re.IGNORECASE)
CONCRETE_CASE = re.compile(r"(?:\d|[\x60\"'][^\x60\"']+[\x60\"'])")
DOMAIN_BOUND = re.compile(
    r"\b([A-Za-z_]\w*)\s*(>=|<=|>|<)\s*(-?\d{1,9})(?!\d|[.,]\d)",
)
CASE_VALUE = re.compile(r"\b([A-Za-z_]\w*)\s*=\s*(-?\d{1,9})(?!\d|[.,]\d)")
SIGNIFICANT_FINDINGS = {"main_blocker", "main_subset", "minor"}
FINDING_SEVERITY = {"outside_domain": 0, "optional": 0, "minor": 1, "main_subset": 2, "main_blocker": 3}
OUTCOME_FROM_FINDINGS = {"main_blocker": "not_met", "main_subset": "partly_met"}
UNSAFE_EXPLANATION = re.compile(
    r"(?:[\r\n]|^\s*[#>]|(?<!\w)\d+\s*/\s*\d+|"
    r"\b(?:оценк\w*|(?:итогов\w*|предварительн\w*|общ\w*)\s+балл\w*|"
    r"(?:основн\w*|все)\s+(?:требован\w*|задач\w*)\s+(?:не\s+)?выполнен\w*|"
    r"(?:FAILED|COMPLETE|UNKNOWN|MINOR|PARTIAL))\b)",
    re.IGNORECASE,
)


def short_explanation(value, fallback):
    if not value or UNSAFE_EXPLANATION.search(value):
        return fallback
    return value.strip()


def matching_ref(left, right):
    return bool(left and right and left["source_id"] == right["source_id"] and (
        left["quote"] in right["quote"] or right["quote"] in left["quote"]
    ))


def source_label(sources, ref):
    source = sources[ref["source_id"]]
    return f"{ref['source_id']} ({source['name']})"


def valid_task_ref(ref, sources):
    source = read_ref(ref, sources)
    if not source or source.get("rubric_only"):
        return False
    quote = ref["quote"].strip()
    if README_NAME.search(source["name"]):
        statement = "\n".join(
            item["text"] for item in sources.values()
            if item["origin"] in ("request", "previous_request", "restored_request")
            and not item.get("rubric_only")
        )
        if not any(README_AS_TASK.search(line) for line in rubric_lines(statement) if line):
            return False
    return bool(
        not CODE_FILE.search(source["name"])
        and not SECTION_HEADING.fullmatch(quote)
        and not RUBRIC_HEADING.fullmatch(quote)
        and not CODE_LINE_START.match(quote)
        and not any(pattern.fullmatch(quote) for pattern in (
            REVIEW_ONLY, TASK_UNAVAILABLE, GRADE_REQUEST_ONLY,
        ))
        and any(quote in line or line in quote
                for line in rubric_lines(source["text"]) if line and len(line) > 3)
        and any(char.isalpha() for char in quote)
    )


def valid_implementation_ref(ref, sources):
    source = read_ref(ref, sources)
    return bool(source and not source.get("rubric_only") and any(
        fragment.strip() and CODE_FRAGMENT.search(context)
        for fragment, context in code_occurrences(ref, source)
    ))


def masked_code(source):
    text = source["text"]
    if PYTHON_SOURCE.search(source["name"]):
        tokens = PYTHON_TOKEN
    elif C_SOURCE.search(source["name"]):
        tokens = C_TOKEN
    else:
        tokens = MIXED_CODE_TOKEN

    def blank(token):
        return re.sub(r"[^\r\n]", " ", token.group())

    def mask(token):
        if tokens is MIXED_CODE_TOKEN:
            if token.lastgroup == "pycomment" and C_INCLUDE.match(token.group()):
                return token.group()
            if token.lastgroup == "slash":
                line_start = text.rfind("\n", 0, token.start()) + 1
                prefix = PYTHON_TOKEN.sub(blank, text[line_start:token.start()])
                if prefix.strip() and not C_STATEMENT_PREFIX.search(prefix):
                    division = PYTHON_TOKEN.sub(blank, token.group())
                    if not DEFINITION.search(division):
                        return division
        return blank(token)

    return tokens.sub(mask, text)


def code_occurrences(ref, source):
    """Return occurrences with literals and comments removed at their original offsets."""
    code = masked_code(source)
    for position in re.finditer(re.escape(ref["quote"]), source["text"]):
        start, end = position.span()
        line_start = code.rfind("\n", 0, start) + 1
        line_end = code.find("\n", end)
        yield code[start:end], code[line_start:line_end if line_end >= 0 else len(code)]


def resolves_dependency(ref, evidence, gap, sources):
    if not valid_implementation_ref(ref, sources):
        return False
    anchor = evidence["implementation"]
    if not anchor or matching_ref(ref, anchor):
        return False
    # A definition must name something used in the checked fragment or
    # explicitly requested in the missing-material finding.
    source = read_ref(ref, sources)
    definitions = (
        names for text, _ in code_occurrences(ref, source) for names in DEFINITION.findall(text)
    )
    return any(
        re.search(rf"\b{re.escape(name)}\b", anchor["quote"] + "\n" + gap["detail"])
        for names in definitions for name in names if name
    )


def valid_main_evidence(evidence, sources):
    task = evidence["task"]
    implementation = evidence["implementation"]
    return (
        valid_task_ref(task, sources)
        and valid_implementation_ref(implementation, sources)
        and not matching_ref(task, implementation)
    )


def check_materials(analyst, evaluator, reviewer, sources, *, outcome_confirmed):
    task = analyst["task_ref"]
    implementations = [
        ref for ref in analyst["implementation_refs"] if valid_implementation_ref(ref, sources)
    ]
    resolution = {item["gap_index"]: item["refs"] for item in reviewer["resolved_gaps"]}
    gaps = analyst["missing_information"]
    reviewer_evidence = evidence_from_findings(reviewer, evaluator, sources)
    reasons = []
    task_missing = not valid_task_ref(task, sources)
    implementation_missing = not implementations
    earlier = evidence_from_findings(evaluator, reviewer, sources)
    for key, validate in (("task", valid_task_ref), ("implementation", valid_implementation_ref)):
        if matching_ref(earlier[key], reviewer_evidence[key]) and all(
            validate(ref, sources) for ref in (earlier[key], reviewer_evidence[key])
        ):
            if key == "task":
                task_missing = False
            else:
                implementation_missing = False

    for index, gap in enumerate(gaps):
        if not gap["required"]:
            continue
        kind = gap["kind"]
        target = sources.get(gap["source_id"])
        target_limited = target is not None and target["coverage"] != "full"
        supplemental = bool(SUPPLEMENTARY_MATERIAL.search(gap["detail"]))
        named_dependency = DEPENDENCY_TARGET.search(gap["detail"])
        if outcome_confirmed and not target_limited and not task_missing and not implementation_missing:
            if supplemental and not named_dependency:
                # An example, formatting detail, or comment isn't additional
                # source evidence when the main result is already established.
                continue
            if kind == "task" and TASK_UNAVAILABLE.fullmatch(gap["detail"].strip()):
                continue
        if kind == "implementation" and not implementation_missing and named_dependency:
            kind = "dependency"
        if kind == "dependency" and not (task_missing or implementation_missing or target_limited):
            if not named_dependency:
                evidence = reviewer_evidence["implementation"]
                if (not evidence or not any(
                        name in gap["detail"] for name in invoked_names(evidence["quote"])
                )) and outcome_confirmed and supplemental:
                    continue
        refs = resolution.get(index, [])
        visible = [ref for ref in refs if read_ref(ref, sources)]
        if kind == "task":
            accepted = next(
                (ref for ref in visible if valid_task_ref(ref, sources)
                 and matching_ref(ref, reviewer_evidence["task"])
                 and (target is None or ref["source_id"] == gap["source_id"])),
                None,
            )
            if accepted:
                task_missing = False
                continue
        elif kind == "implementation":
            if any(valid_implementation_ref(ref, sources)
                   and matching_ref(ref, reviewer_evidence["implementation"])
                   and (target is None or ref["source_id"] == gap["source_id"])
                   for ref in visible):
                implementation_missing = False
                continue
        elif any(
            resolves_dependency(ref, reviewer_evidence, gap, sources)
            and (target is None or ref["source_id"] == gap["source_id"])
            for ref in visible
        ):
            continue

        name = f" «{target['name']}»" if target else ""
        detail = short_explanation(gap["detail"], "Уточните, какой фрагмент нужно приложить.")
        reasons.append(withheld(
            "missing_material",
            f"Не удалось подтвердить необходимый материал{name}. {detail}",
        ))

    if task_missing:
        reasons.append(withheld("missing_task", "Приложите условие лабораторной работы."))
    if implementation_missing:
        reasons.append(withheld("missing_implementation", "Приложите проверяемую реализацию."))

    return reasons


def invoked_names(code):
    return re.findall(r"\b([A-Za-z_]\w*)\s*\(", code)


def grounded_finding(finding, sources):
    if not valid_main_evidence(finding, sources):
        return False
    if finding["kind"] == "main_subset":
        return bool(
            valid_task_ref(finding["domain"], sources)
            and finding["failing_case"] and finding["working_case"]
            and finding["failing_case"].strip() != finding["working_case"].strip()
            and not excluded_input(finding["domain"]["quote"], finding["working_case"])
        )
    return True


def grounded_reason(reason, sources, anchors):
    return bool(
        reason and reason["refs"]
        and all(read_ref(ref, sources) for ref in reason["refs"])
        and any(matching_ref(ref, anchor) for ref in reason["refs"] for anchor in anchors)
    )


def excluded_input(domain, failing_case):
    if NONEMPTY_DOMAIN.search(domain) and EMPTY_INPUT.match(failing_case):
        if not EMPTY_STRING.match(failing_case) or NONEMPTY_STRING.search(domain):
            return True
    values = {match[1]: int(match[2]) for match in CASE_VALUE.finditer(failing_case)}
    for match in DOMAIN_BOUND.finditer(domain):
        key, comparison, raw_bound = match.groups()
        if key not in values:
            continue
        value, bound = values[key], int(raw_bound)
        if {
            ">=": value < bound, ">": value <= bound,
            "<=": value > bound, "<": value >= bound,
        }[comparison]:
            return True
    return False


def unreachable_statement(ref, implementation, sources):
    if ref["source_id"] != implementation["source_id"]:
        return False
    source = sources[ref["source_id"]]
    if not PYTHON_SOURCE.search(source["name"]):
        return False
    text = source["text"]
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError):
        return False

    def line_span(quote):
        start = text.find(quote)
        if start < 0 or text.find(quote, start + 1) >= 0:
            return None
        first = text.count("\n", 0, start) + 1
        return first, first + quote.count("\n")

    control = line_span(ref["quote"])
    unreachable = line_span(implementation["quote"])
    if control is None or unreachable is None:
        return False
    first_control, last_control = control
    first_fault, last_fault = unreachable
    if last_control >= first_fault:
        return False
    for node in ast.walk(tree):
        for _, body in ast.iter_fields(node):
            if not isinstance(body, list):
                continue
            terminal = False
            for statement in body:
                if not isinstance(statement, ast.stmt):
                    continue
                if terminal and statement.lineno <= first_fault <= last_fault <= statement.end_lineno:
                    return True
                if (
                    isinstance(statement, (ast.Return, ast.Raise, ast.Break, ast.Continue))
                    and first_control <= statement.lineno <= statement.end_lineno <= last_control
                ):
                    terminal = True
    return False


def counterevidence(reason, finding, sources):
    anchors = (finding["task"], finding["implementation"], finding["domain"])
    if not grounded_reason(reason, sources, anchors):
        return False
    for ref in reason["refs"]:
        if any(matching_ref(ref, anchor) for anchor in anchors):
            continue
        if (
            valid_task_ref(ref, sources) and finding["failing_case"]
            and excluded_input(ref["quote"], finding["failing_case"])
        ):
            return True
        if valid_implementation_ref(ref, sources) and unreachable_statement(
            ref, finding["implementation"], sources
        ):
            return True
    return False


def factual_findings(report, sources):
    findings = []
    excluded_subset = False
    unsupported_minor = False
    for finding in report["findings"]:
        detail = finding["consequence"]
        if (
            finding["kind"] == "minor" and MISSING_TASK_CLAIM.search(detail)
            and valid_task_ref(report["main_evidence"]["task"], sources)
        ):
            unsupported_minor = True
            finding = {
                **finding,
                "kind": "optional",
                "consequence": "Условие предоставлено в доступных материалах.",
            }
        if (
            finding["kind"] in SIGNIFICANT_FINDINGS and grounded_finding(finding, sources)
            and finding["failing_case"] and valid_task_ref(finding["domain"], sources)
            and excluded_input(finding["domain"]["quote"], finding["failing_case"])
        ):
            working = finding["working_case"]
            excluded_subset |= bool(
                working and CONCRETE_CASE.search(working)
                and not excluded_input(finding["domain"]["quote"], working)
            )
            finding = {
                **finding,
                "kind": "outside_domain",
                "consequence": "Указанный контрпример исключён явным условием задания.",
            }
        findings.append(finding)
    report = {**report, "findings": findings}
    if (
        excluded_subset and report["status"] == "PARTIAL"
        and report["main_outcome"] == "partly_met"
        and not any(item["kind"] in OUTCOME_FROM_FINDINGS for item in findings)
    ):
        report["status"] = "MINOR" if any(item["kind"] == "minor" for item in findings) else "COMPLETE"
        report["main_outcome"] = "met"
    if (
        unsupported_minor and report["status"] == "MINOR" and report["main_outcome"] == "met"
        and not any(item["kind"] in SIGNIFICANT_FINDINGS for item in findings)
    ):
        report["status"] = "COMPLETE"
    return report


def reconcile_findings(evaluator, reviewer, sources):
    final = {finding["id"]: finding for finding in reviewer["findings"]}
    original = {finding["id"]: finding for finding in evaluator["findings"]}
    resolutions = {item["evaluator_id"]: item for item in reviewer["resolutions"]}
    accepted = []
    conflict = bool(set(resolutions) - set(original))
    resolved_findings = set()
    for finding_id, finding in original.items():
        resolution = resolutions.get(finding_id)
        significant = finding["kind"] in SIGNIFICANT_FINDINGS
        if not resolution:
            conflict |= significant
            continue
        decision = resolution["decision"]
        updated = final.get(resolution["finding_id"])
        consequential = significant or (updated is not None and updated["kind"] in SIGNIFICANT_FINDINGS)
        anchors = (finding["task"], finding["implementation"], finding["domain"])
        if decision == "keep":
            valid = (
                updated and updated["kind"] == finding["kind"]
                and grounded_finding(finding, sources) and grounded_finding(updated, sources)
                and matching_ref(updated["task"], finding["task"])
                and matching_ref(updated["implementation"], finding["implementation"])
            )
        else:
            valid = grounded_reason(resolution["reason"], sources, anchors)
            if significant and (
                decision == "discard" or updated is None
                or FINDING_SEVERITY[updated["kind"]] < FINDING_SEVERITY[finding["kind"]]
            ):
                valid = counterevidence(resolution["reason"], finding, sources)
            if decision == "refine":
                valid = (
                    valid and updated and grounded_finding(updated, sources)
                    and matching_ref(updated["task"], finding["task"])
                    and matching_ref(updated["implementation"], finding["implementation"])
                )
            else:
                valid = valid and resolution["finding_id"] is None
        if not valid:
            conflict |= consequential
            if not consequential:
                print(f"[Quality Control] Пропущено непроверяемое замечание Evaluator {finding_id}.", flush=True)
            continue
        if updated:
            if updated["id"] in resolved_findings:
                conflict |= consequential
                continue
            resolved_findings.add(updated["id"])
        explanation = (
            short_explanation(resolution["reason"]["explanation"], "См. проверенные ссылки.")
            if resolution["reason"] and decision != "keep" else None
        )
        accepted.append({
            "evaluator_id": finding_id,
            "decision": decision,
            "finding_id": resolution["finding_id"],
            "explanation": explanation,
            "refs": resolution["reason"]["refs"] if explanation else [],
        })
    for finding in final.values():
        if not grounded_finding(finding, sources):
            if finding["kind"] in SIGNIFICANT_FINDINGS:
                conflict = True
            else:
                print(f"[Quality Control] Пропущено непроверяемое замечание Reviewer {finding['id']}.", flush=True)
    return accepted, conflict


def evidence_from_findings(report, counterpart, sources):
    evidence = report["main_evidence"]
    if valid_main_evidence(evidence, sources):
        return evidence
    confirmed = [
        item for item in counterpart["findings"]
        if item["kind"] in OUTCOME_FROM_FINDINGS and grounded_finding(item, sources)
    ]
    for finding in report["findings"]:
        if (
            finding["kind"] in OUTCOME_FROM_FINDINGS
            and grounded_finding(finding, sources)
            and any(
                matching_ref(finding["task"], other["task"])
                and matching_ref(finding["implementation"], other["implementation"])
                for other in confirmed
            )
        ):
            return {
                "task": finding["task"],
                "implementation": finding["implementation"],
                "explanation": finding["consequence"],
            }
    return evidence


def choose_status(evaluator, reviewer, sources):
    evaluator = factual_findings(evaluator, sources)
    reviewer = factual_findings(reviewer, sources)
    key_evidence = (
        evidence_from_findings(evaluator, reviewer, sources),
        evidence_from_findings(reviewer, evaluator, sources),
    )
    decisions, conflict = reconcile_findings(evaluator, reviewer, sources)
    if any(not valid_main_evidence(evidence, sources) for evidence in key_evidence):
        conflict = True
    outcomes = (evaluator["main_outcome"], reviewer["main_outcome"])
    changed = outcomes[0] != outcomes[1] or evaluator["status"] != reviewer["status"]
    if changed:
        anchors = [evidence[field] for evidence in key_evidence for field in ("task", "implementation")]
        if not grounded_reason(reviewer["change_reason"], sources, anchors):
            conflict = True

    reviewer_findings = [
        finding for finding in reviewer["findings"] if grounded_finding(finding, sources)
    ]
    kinds = {finding["kind"] for finding in reviewer_findings}
    if "main_blocker" in kinds:
        status = "FAILED"
    elif "main_subset" in kinds:
        status = "PARTIAL"
    elif outcomes[1] == "met":
        status = "MINOR" if "minor" in kinds else "COMPLETE"
    else:
        status = "UNKNOWN"

    reconciled_primary = {
        item["finding_id"] for item in decisions if item["decision"] in ("keep", "refine")
    }
    shared_conclusion = any(
        finding["id"] in reconciled_primary and finding["kind"] in OUTCOME_FROM_FINDINGS
        for finding in reviewer_findings
    )
    justified_change = changed and (
        outcomes[1] in OUTCOME_FROM_FINDINGS.values()
        and any(OUTCOME_FROM_FINDINGS.get(kind) == outcomes[1] for kind in kinds)
        or bool(decisions)
    )
    contradictory_finding = any(
        OUTCOME_FROM_FINDINGS.get(kind) not in (None, outcomes[1]) for kind in kinds
    )
    contradictory_evaluator = any(
        OUTCOME_FROM_FINDINGS.get(item["kind"]) not in (None, outcomes[0])
        for item in evaluator["findings"] if grounded_finding(item, sources)
    )
    if contradictory_finding and not shared_conclusion:
        conflict = True
    if contradictory_evaluator and not decisions:
        conflict = True
    if "main_blocker" in kinds and "main_subset" in kinds:
        conflict = True
    if outcomes[0] != outcomes[1] and not (shared_conclusion or justified_change):
        conflict = True
    if "undetermined" in outcomes and not (shared_conclusion or justified_change):
        conflict = True
    if status != "UNKNOWN":
        corrected = changed and bool(decisions) and justified_change
        shared_minor = status == "MINOR" and any(
            finding["id"] in reconciled_primary and finding["kind"] == "minor"
            for finding in reviewer_findings
        )
        if status != reviewer["status"] and not (shared_conclusion or shared_minor or corrected):
            conflict = True
        evaluator_grade = calculate_grade(evaluator["status"])
        if (changed and evaluator_grade is not None and calculate_grade(status) > evaluator_grade
                and not corrected):
            conflict = True

    return ("UNKNOWN" if conflict else status), decisions, conflict, reviewer_findings


TOPIC_ALIASES = (
    ("сумм", "слож", "прибав", "addition", "sum"),
    ("разност", "вычит", "subtract"),
    ("произвед", "умнож", "product", "multip"),
    ("частн", "делени", "divide", "division"),
    ("ввод", "считыв", "вводит", "чтени", "прочита", "input", "scanf", "cin"),
    ("вывод", "вывест", "печата", "печать", "print", "printf", "cout"),
    ("максим", "наибол", "maximum"),
    ("миним", "наимен", "minimum"),
)
GENERIC_TOPIC = re.compile(r"^(?:коррект|правил|налич|работ|элемент|результ|выполн|числ|критер)")
PRIMARY_CRITERION = re.compile(
    r"^\s*(?:(?:правильн\w*|корректн\w*)\s+)?(?:решени\w*|выполнени\w*|реализаци\w*)"
    r"\s+(?:(?:исходн\w*|основн\w*|поставленн\w*)\s+)?"
    r"(?:задач\w*|задани\w*|требовани\w*|операци\w*)[\s.!]*$",
    re.IGNORECASE,
)
RESULT_ASSIGNMENT = re.compile(r"\b(?P<target>[A-Za-z_]\w*)\s*=(?!=)(?P<value>[^;\r\n]+)")
CODE_NAME = re.compile(r"\b[A-Za-z_]\w*\b")


def meaningful_topics(text):
    topics = set()
    for word in re.findall(r"[A-Za-zА-Яа-яЁё]{3,}", text.casefold()):
        if GENERIC_TOPIC.match(word):
            continue
        for group in TOPIC_ALIASES:
            if any(word.startswith(prefix) for prefix in group):
                topics.add(group[0])
                break
        else:
            if len(word) >= 5:
                topics.add(word[:5])
    return topics


def finding_topics(finding):
    description = finding["consequence"]
    # In an "actual instead of expected" description the scored requirement
    # is the expected behavior. The actual operation can be a rubric item
    # in its own right.
    described = re.split(r"\bвместо\b", description, maxsplit=1, flags=re.IGNORECASE)[-1]
    return meaningful_topics(described)


def reads_faulty_result(evidence, fault, source, code):
    """Recognize a direct use of the faulty assignment or a simple copy of it."""
    assignments = tuple(RESULT_ASSIGNMENT.finditer(code))
    faults = tuple(re.finditer(re.escape(fault["quote"]), source["text"]))
    for occurrence in re.finditer(re.escape(evidence["quote"]), source["text"]):
        start, end = occurrence.span()
        # Ignore a plain assignment target when identifying reads in the quotation.
        expression = RESULT_ASSIGNMENT.sub(r"\g<value>", code[start:end])
        names = set(CODE_NAME.findall(expression))
        if not names:
            continue
        affected = set()
        for assignment in assignments:
            if assignment.start() >= start:
                break
            if (
                any(
                    issue.start() < start and issue.start() < assignment.end()
                    and assignment.start() < issue.end()
                    for issue in faults
                )
                or assignment["value"].strip() in affected
            ):
                affected.add(assignment["target"])
        if names & affected:
            return True
    return False


def score_rubric(criteria, scores, findings, sources):
    awarded = {score["criterion_id"]: score for score in scores}
    expected = {criterion["id"] for criterion in criteria}
    if set(awarded) != expected:
        return [], withheld(
            "rubric_coverage", "Не получена разбивка по всем исходным критериям преподавателя."
        )
    blocking = {
        finding["id"]: finding
        for finding in findings if finding["kind"] in SIGNIFICANT_FINDINGS
    }
    topics = {key: finding_topics(finding) for key, finding in blocking.items()}
    bindings = {}
    for criterion in criteria:
        identifier = criterion["id"]
        score = awarded[identifier]
        anchors = score.get("finding_ids", ())
        if len(set(anchors)) != len(anchors) or any(key not in blocking for key in anchors):
            return [], withheld("rubric_fact_reference", "Разбивка ссылается на неподтверждённое замечание.")
        criterion_topics = meaningful_topics(criterion["name"])
        main_requirement = bool(PRIMARY_CRITERION.fullmatch(criterion["name"]))
        bindings[identifier] = set(anchors) | {
            key for key, fact_topics in topics.items()
            if criterion_topics & fact_topics
            or (main_requirement and blocking[key]["kind"] in OUTCOME_FROM_FINDINGS)
        }

    rows = []
    unbound = blocking.keys() - set().union(*bindings.values())
    code_by_source = {}
    for criterion in criteria:
        score = awarded[criterion["id"]]
        maximum = criterion["maximum"]
        if not 0 <= score["earned"] <= maximum:
            return [], withheld(
                "rubric_score_range",
                f"Баллы по критерию «{criterion['name']}» вне диапазона от 0 до {maximum}.",
            )
        evidence = score.get("evidence", ())
        if any(not valid_implementation_ref(ref, sources) for ref in evidence):
            return [], withheld(
                "rubric_fact_reference",
                f"Для пункта «{criterion['name']}» указана непроверяемая ссылка на реализацию.",
            )
        if score["earned"] == maximum and bindings[criterion["id"]]:
            return [], withheld(
                "rubric_fact_conflict",
                f"Полный балл за «{criterion['name']}» противоречит подтверждённому замечанию.",
            )
        if score["earned"] == maximum and blocking:
            independent = []
            dependent = False
            for ref in evidence:
                source_id = ref["source_id"]
                source = sources[source_id]
                if source_id not in code_by_source:
                    code_by_source[source_id] = masked_code(source)
                if any(
                    source_id == fault["source_id"]
                    and reads_faulty_result(ref, fault, source, code_by_source[source_id])
                    for fault in (finding["implementation"] for finding in blocking.values())
                ):
                    dependent = True
                else:
                    independent.append(ref)
            if (unbound or dependent) and not any(
                not any(matching_ref(ref, blocking[key]["implementation"]) for key in unbound)
                and meaningful_topics(criterion["name"]) & meaningful_topics(ref["quote"])
                for ref in independent
            ):
                return [], withheld(
                    "rubric_unresolved_fact",
                    f"Для полного балла за «{criterion['name']}» нужно отделить его выполнение "
                    "от подтверждённого нарушения.",
                )
        rows.append({
            "name": criterion["name"],
            "earned": score["earned"],
            "maximum": maximum,
            "reason": short_explanation(
                score["reason"], "Дополнительное пояснение по критерию не включено."
            ),
            "criterion_id": criterion["id"],
            "source_ref": criterion["source_ref"],
        })
    return rows, None


def finalize_report(analyst, evaluator, reviewer, sources, rubric, extra_reasons=()):
    status, decisions, conflict, findings = choose_status(evaluator, reviewer, sources)
    reasons = check_materials(
        analyst, evaluator, reviewer, sources, outcome_confirmed=status != "UNKNOWN"
    )
    # Причины, заданные вызывающим кодом, например подозрение на внедрение инструкций.
    reasons.extend(extra_reasons)
    if conflict and (not reasons or evaluator["status"] != reviewer["status"]):
        reasons.append(withheld(
            "unresolved_conflict", "Агенты не согласовали вывод по основному требованию или его источники."
        ))
    if reasons:
        status = "UNKNOWN"
    elif status == "UNKNOWN":
        reasons.append(withheld(
            "undetermined_outcome", "Не удалось установить выполнение основного требования."
        ))

    coverage = "limited" if status == "UNKNOWN" else "sufficient"
    scale = {"none": "default", "valid": "teacher", "unresolved": "unresolved"}[rubric["state"]]
    rows = []
    earned = maximum = None
    if scale == "unresolved":
        reasons.append(rubric["reason"])
    elif status != "UNKNOWN":
        if scale == "teacher":
            rows, error = score_rubric(rubric["criteria"], reviewer["criteria_scores"], findings, sources)
            if error:
                reasons.append(error)
            else:
                earned = sum(row["earned"] for row in rows)
                maximum = sum(row["maximum"] for row in rows)
        else:
            earned = calculate_grade(status)
            maximum = 5

    if status == "UNKNOWN":
        kept = {item["finding_id"] for item in decisions if item["decision"] == "keep"}
        findings = [finding for finding in findings if finding["id"] in kept]
    errors = []
    recommendations = []
    published_findings = []
    for finding in findings:
        label = FINDING_LABELS[finding["kind"]]
        consequence = short_explanation(finding["consequence"], label + ".")
        location = source_label(sources, finding["implementation"])
        excerpt = finding["implementation"]["quote"]
        detail = f"{label}. {consequence} Источник: {location}, «{excerpt}»."
        if finding["kind"] == "main_subset":
            failed = short_explanation(finding["failing_case"], "допустимая группа входов")
            working = short_explanation(finding["working_case"], "другая допустимая группа входов")
            detail += f" Сбой: {failed}. Корректный случай: {working}."
        target = errors if finding["kind"] in SIGNIFICANT_FINDINGS else recommendations
        if detail not in target:
            target.append(detail)
            published_findings.append({**finding, "consequence": consequence})
    compliance = STATUS_DESCRIPTIONS[status]
    justification = " ".join(item["message"] for item in reasons) or compliance
    return {
        "status": status, "custom_criteria": scale != "default",
        "criteria_scores": rows,
        "custom_grade": f"{earned}/{maximum}" if earned is not None and scale == "teacher" else None,
        "summary": "Статический анализ доступных материалов.",
        "compliance": compliance, "errors": errors, "recommendations": recommendations,
        "justification": justification,
        "grading": {
            "scale": scale, "earned": earned, "maximum": maximum, "withheld_reasons": reasons,
        },
        "coverage": coverage,
        "findings": published_findings,
        "resolutions": decisions,
    }


def escape_markdown(value):
    # Backslashes alone do not escape HTML, including angle brackets in code excerpts.
    return re.sub(r"([\\\x60*_\[\]()<>&|~#!])", r"\\\1", value.replace("\r", " ").replace("\n", " "))


def format_checked_grade(report):
    grading = report["grading"]
    scale = {
        "default": "Ориентировочная шкала LabExpert",
        "teacher": "Шкала преподавателя",
        "unresolved": "Шкала преподавателя неприменима",
    }[grading["scale"]]
    lines = [f"**Статус выполнения: {report['status']}**", scale + "."]
    if grading["earned"] is None:
        lines.append("Оценка не выставлена.")
        lines.extend(escape_markdown(reason["message"]) for reason in grading["withheld_reasons"])
    else:
        lines.extend([f"**{grading['earned']}/{grading['maximum']}**", report["justification"]])
    if report["criteria_scores"]:
        rows = ["| Критерий | Баллы | Обоснование |", "| --- | --- | --- |"]
        for row in report["criteria_scores"]:
            name = escape_markdown(row["name"])
            reason = escape_markdown(row["reason"])
            rows.append(f"| {name} | {row['earned']}/{row['maximum']} | {reason} |")
        lines.append("\n".join(rows))
    return "\n\n".join(lines)


def format_resolutions(report):
    decisions = {"discard": "отклонено", "refine": "уточнено"}
    lines = []
    for resolution in report["resolutions"]:
        if resolution["decision"] not in decisions:
            continue
        label = decisions[resolution["decision"]]
        refs = "; ".join(
            escape_markdown(f"{ref['source_id']}: «{ref['quote']}»") for ref in resolution["refs"]
        )
        explanation = escape_markdown(resolution["explanation"])
        lines.append(f"- Замечание {escape_markdown(resolution['evaluator_id'])} {label}. {explanation} {refs}")
    if not lines:
        return ""
    return "### Уточнения проверки\n\n" + "\n".join(lines)



def format_grade(
    status,
    custom_criteria=False,
    custom_grade=None,
    justification=""
):

    status = normalize_status(status)

    if status == "UNKNOWN":

        return (
            "Оценка не выставлена.\n\n"
            "Недостаточно информации для "
            "обоснованного оценивания."
        )

    if custom_criteria:

        if not isinstance(custom_grade, str):
            return (
                "Оценка не выставлена: "
                "не удалось применить критерии преподавателя."
            )

        grade = custom_grade.strip()

        if not grade:
            return (
                "Оценка не выставлена: "
                "не удалось применить критерии преподавателя."
            )

        result = (
            f"**{grade}** — "
            "по предоставленным критериям преподавателя."
        )

    else:

        grade = calculate_grade(status)

        result = (
            f"**{grade}/5** — "
            f"{STATUS_DESCRIPTIONS[status]}\n\n"
            "*Оценка по ориентировочной шкале LabExpert.*"
        )

    if justification:
        result += f"\n\n{justification.strip()}"

    return result


def format_final_answer(report):

    checked = "grading" in report
    sections = (
        ("Общая информация", "summary"),
        ("Соответствие заданию", "compliance"),
        ("Обнаруженные ошибки", "errors"),
        ("Рекомендации", "recommendations")
    )

    parts = []

    for title, key in sections:

        value = report.get(key)

        if isinstance(value, list):

            content = "\n".join(
                f"- {escape_markdown(item) if checked else item}"
                for item in value
                if isinstance(item, str) and item.strip()
            )

        elif isinstance(value, str):

            content = value.strip()

        else:

            content = ""

        if not content:

            if key == "errors" and checked and report["coverage"] == "limited":
                content = "Проверка ограничена. См. причины отказа в оценивании."
            elif key == "errors" and value == []:
                content = (
                    "Подтвержденных ошибок не обнаружено."
                )
            else:
                content = "Недостаточно информации."

        parts.append(
            f"### {title}\n\n{content}"
        )

    grade = format_checked_grade(report) if checked else format_grade(
        status=report.get("status", "UNKNOWN"),
        custom_criteria=(
            report.get("custom_criteria") is True
        ),
        custom_grade=report.get("custom_grade"),
        justification=report.get(
            "justification", ""
        ) or ""
    )

    if checked:
        resolutions = format_resolutions(report)
        if resolutions:
            parts.append(resolutions)

    parts.append(
        "### Предварительная оценка\n\n"
        + grade
    )

    parts.append(
        "*Окончательное решение об оценке "
        "принимает преподаватель.*"
    )

    return "\n\n".join(parts)


# ==========================================
# SELF TEST
# ==========================================

if __name__ == "__main__":

    print("=" * 50)
    print("LABEXPERT — QUALITY CONTROL TEST")
    print("GRAPE TEAM | V1.6")
    print("=" * 50)

    tests = [
        ("COMPLETE", 5),
        ("MINOR", 4),
        ("PARTIAL", 3),
        ("FAILED", 2),
        ("UNKNOWN", None),
        ("INVALID", None),
        ("failed", 2),
        (" COMPLETE ", 5),
        (None, None)
    ]

    passed = 0

    for status, expected in tests:

        actual = calculate_grade(status)

        success = actual == expected

        if success:
            passed += 1

        label = "OK" if success else "FAIL"

        print(
            f"[{label}] {status}: "
            f"{actual} | expected: {expected}"
        )

    report = parse_agent_json("""
    {
        "summary": "Проверка лабораторной на Python.",
        "compliance": "Вместо сложения выполняется вычитание.",
        "errors": [
            "Используется a - b вместо a + b."
        ],
        "recommendations": [
            "Заменить вычитание на сложение."
        ],
        "status": "FAILED",
        "custom_criteria": false,
        "custom_grade": null,
        "justification": "Основная операция реализована неверно."
    }
    """)

    answer = format_final_answer(report)

    assert "**2/5**" in answer
    assert "принимает преподаватель" in answer

    assert "**5/5**" in format_grade("COMPLETE")
    assert "**3/5**" in format_grade("PARTIAL")

    assert "Оценка не выставлена" in format_grade(
        "UNKNOWN"
    )

    assert "**8/10**" in format_grade(
        status="PARTIAL",
        custom_criteria=True,
        custom_grade="8/10"
    )

    assert "Оценка не выставлена" in format_grade(
        status="COMPLETE",
        custom_criteria=True
    )

    print("\n--- FORMATTED ANSWER ---\n")

    print(answer)

    print(f"\nGrade tests: {passed}/{len(tests)}")

    assert passed == len(tests)

    print("=" * 50)
    print("[Quality Control] ALL TESTS PASSED")
    print("=" * 50)
