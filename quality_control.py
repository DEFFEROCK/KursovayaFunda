import json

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

    result = json.loads(text)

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
                f"- {item}"
                for item in value
                if isinstance(item, str) and item.strip()
            )

        elif isinstance(value, str):

            content = value.strip()

        else:

            content = ""

        if not content:

            if key == "errors" and value == []:
                content = (
                    "Подтвержденных ошибок не обнаружено."
                )
            else:
                content = "Недостаточно информации."

        parts.append(
            f"### {title}\n\n{content}"
        )

    grade = format_grade(
        status=report.get("status", "UNKNOWN"),
        custom_criteria=(
            report.get("custom_criteria") is True
        ),
        custom_grade=report.get("custom_grade"),
        justification=report.get(
            "justification", ""
        ) or ""
    )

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
