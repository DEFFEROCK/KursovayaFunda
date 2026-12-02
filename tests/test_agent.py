import json
import unittest
from contextlib import ExitStack, redirect_stdout
from copy import deepcopy
from io import StringIO
from types import SimpleNamespace
from unittest.mock import Mock, patch

import agent
from quality_control import parse_agent_json


TASK = "Прочитать два целых числа и вывести их сумму."
REQUEST = "Проверь лабораторную работу.\nЗадание:\n" + TASK
INPUT = "a = int(input())\nb = int(input())\n"
CORRECT = "print(a + b)"
INCORRECT = "print(a - b)"
RUBRIC = "\nКритерии:\nВвод: 2 балла\nСложение: 8 баллов\nСуммарно: 10 баллов"
EXTERNAL_RUBRIC_REQUEST = "\nПри оценивании используй критерии преподавателя из приложения к заданию."
SOURCE = "S2"


def ref(quote, source="S1"):
    return {"source_id": source, "quote": quote}


def reports_for(implementation, *, task=TASK, defect=None, source=SOURCE):
    task_ref = ref(task)
    code_ref = ref(implementation, source)
    analyst = {
        "language": "Python",
        "goal": "Проверить основное требование",
        "main_requirement": task,
        "requirements": [task],
        "criteria": "",
        "custom_criteria": False,
        "task_ref": task_ref,
        "implementation_refs": [code_ref],
        "rubric_ref": None,
        "missing_information": [],
    }
    evaluator = {
        "status": "FAILED" if defect else "COMPLETE",
        "main_outcome": "not_met" if defect else "met",
        "main_evidence": {
            "task": task_ref,
            "implementation": code_ref,
            "explanation": "Вывод основан на представленном коде.",
        },
        "findings": [],
    }
    if defect:
        evaluator["findings"].append({
            "id": "F1",
            "kind": "main_blocker",
            "task": task_ref,
            "implementation": code_ref,
            "consequence": defect,
            "domain": None,
            "failing_case": None,
            "working_case": None,
        })
    reviewer = {
        **deepcopy(evaluator),
        "resolutions": [
            {"evaluator_id": "F1", "decision": "keep", "finding_id": "F1", "reason": None}
        ] if defect else [],
        "change_reason": None,
        "resolved_gaps": [],
        "rubric_ref": None,
        "criteria_scores": [],
    }
    return analyst, evaluator, reviewer


def score(identifier, earned, reason, *, evidence=None):
    row = {"criterion_id": identifier, "earned": earned, "reason": reason}
    if evidence:
        row["evidence"] = [evidence]
    return row


def dependency_reports(call, definition):
    reports = reports_for(call)
    reports[0]["missing_information"] = [{
        "kind": "dependency", "required": True, "source_id": SOURCE,
        "detail": "Нужно определение compute.",
    }]
    reports[2]["resolved_gaps"] = [{"gap_index": 0, "refs": [ref(definition, SOURCE)]}]
    return reports


def transcript(content):
    return SimpleNamespace(
        message=SimpleNamespace(
            content=content if isinstance(content, str) else json.dumps(content, ensure_ascii=False),
        ),
        done_reason="stop",
    )


class AgentExecutionCase(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.model = stack.enter_context(patch.object(agent.client, "chat"))
        self.mcp = stack.enter_context(patch.object(agent, "run_mcp_tool", return_value='{"results":[]}'))
        stack.enter_context(patch.object(agent, "MCP_CACHE", {}))
        stack.enter_context(patch.object(agent, "MCP_ENABLED", True))
        stack.enter_context(patch.object(agent, "GITHUB_CACHE", {}))
        self.github = stack.enter_context(patch.object(agent, "read_github_from_message"))
        stack.enter_context(redirect_stdout(StringIO()))

    def ask(self, replies, request, files=None):
        self.model.side_effect = [transcript(reply) for reply in replies]
        callback = Mock()
        answer = agent.ask_agent(request, files=files, result_callback=callback)
        self.github.assert_not_called()
        return answer, callback

    def analyze(self, reports, request=REQUEST, files=None):
        # Validate fixtures and the callback outside the expected-failure assertions.
        for role, report in zip(("ANALYST", "EVALUATOR", "REVIEWER"), reports, strict=True):
            agent.validate_agent_report(role, report)
        answer, callback = self.ask(reports, request, files)
        callback.assert_called_once()
        result = callback.call_args.args[0]
        self.assertEqual(result["answer"], answer)
        self.assertEqual(result["model"], agent.MODEL)
        roles = ("ANALYST", "EVALUATOR", "REVIEWER")
        self.assertEqual(
            [call.kwargs["format"] for call in self.model.call_args_list],
            [agent.AGENT_SCHEMAS[role] for role in roles],
        )

        report = json.loads(result["reviewer"])
        grade = report["grading"]
        self.assertIn(f"Статус выполнения: {report['status']}", answer)
        self.assertIn("Исходный код не запускался", answer)
        if grade["earned"] is None:
            self.assertIsNone(grade["maximum"])
            self.assertTrue(grade["withheld_reasons"])
            self.assertIn("Оценка не выставлена", answer)
        else:
            self.assertIs(type(grade["earned"]), int)
            self.assertIs(type(grade["maximum"]), int)
            self.assertIn(f"**{grade['earned']}/{grade['maximum']}**", answer)
            self.assertFalse(grade["withheld_reasons"])
        return report, answer, result["mcp"]


def outcome(report):
    grade = report["grading"]
    return report["status"], grade["earned"], grade["maximum"]


def reasons(report):
    return {reason["code"] for reason in report["grading"]["withheld_reasons"]}


class RoutingTests(unittest.TestCase):
    def test_plain_questions_use_assistant_and_code_uses_analysis(self):
        examples = (
            ("Как работает список в Python?", None, "assistant"),
            ("Проверь лабораторную работу.", None, "analysis"),
            ("print(1)", None, "analysis"),
            ("Что делает этот файл?", [{"name": "example.py", "content": "print(1)"}], "analysis"),
            ("https://github.com/octocat/Spoon-Knife", None, "analysis"),
        )
        for request, files, mode in examples:
            with self.subTest(request=request):
                self.assertEqual(agent.route_request(request, files=files), mode)


class JsonValidationTests(unittest.TestCase):
    def test_fenced_json_with_three_valid_role_reports(self):
        fence = chr(96) * 3
        for role, report in zip(
            ("ANALYST", "EVALUATOR", "REVIEWER"), reports_for(CORRECT), strict=True,
        ):
            with self.subTest(role=role):
                raw = fence + "json\n" + json.dumps(report, ensure_ascii=False) + "\n" + fence
                self.assertEqual(agent.validate_agent_report(role, parse_agent_json(raw)), report)

    def test_rejects_malformed_json_and_duplicate_nested_keys(self):
        for raw in ('{"task":', '{"task":{"source_id":"S1","source_id":"S2"}}', '[]'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_agent_json(raw)

    def test_rejects_extra_fields_and_wrong_nested_types(self):
        analyst, _, reviewer = reports_for(CORRECT)
        reviewer["criteria_scores"] = [score("C1", True, "Некорректный тип балла.")]
        for role, report in (
            ("ANALYST", dict(analyst, grade="5/5")),
            ("ANALYST", dict(analyst, custom_criteria="false")),
            ("REVIEWER", reviewer),
        ):
            with self.subTest(role=role, report=report), self.assertRaises(ValueError):
                agent.validate_agent_report(role, report)


class AnalysisTests(AgentExecutionCase):
    def test_plain_assistant_answer_does_not_create_an_analysis(self):
        answer, callback = self.ask(["Список — упорядоченная коллекция."], "Что такое список?")
        self.assertEqual(answer, "Список — упорядоченная коллекция.")
        callback.assert_not_called()
        self.model.assert_called_once()
        self.assertNotIn("format", self.model.call_args.kwargs)

    def test_correct_solution_gets_default_grade(self):
        report, _, _ = self.analyze(
            reports_for(CORRECT), files=[{"name": "lab.py", "content": INPUT + CORRECT}],
        )
        self.assertEqual(outcome(report), ("COMPLETE", 5, 5))
        self.assertEqual(report["grading"]["scale"], "default")

    def test_teacher_rubric_awards_only_successful_work(self):
        reports = reports_for(INCORRECT, defect="Вычитание вместо сложения.")
        reports[2]["criteria_scores"] = [
            score("C2", 0, "Используется вычитание."),
            score("C1", 2, "Оба числа прочитаны."),
        ]
        report, _, _ = self.analyze(
            reports, REQUEST + RUBRIC, [{"name": "lab.py", "content": INPUT + INCORRECT}],
        )
        self.assertEqual(outcome(report), ("FAILED", 2, 10))
        self.assertEqual(report["grading"]["scale"], "teacher")
        self.assertEqual(
            [(row["name"], row["earned"], row["maximum"]) for row in report["criteria_scores"]],
            [("Ввод", 2, 2), ("Сложение", 0, 8)],
        )

    def test_teacher_rubric_can_award_full_points_for_independent_work(self):
        reports = reports_for(INCORRECT, defect="Вычитание вместо сложения.")
        reports[2]["criteria_scores"] = [
            score("C1", 2, "Ввод корректен.", evidence=ref("a = int(input())", SOURCE)),
        ]
        report, _, _ = self.analyze(
            reports,
            REQUEST + "\nКритерии:\nВвод: 2 балла",
            [{"name": "lab.py", "content": INPUT + INCORRECT}],
        )
        self.assertEqual(outcome(report), ("FAILED", 2, 2))

    def test_available_assigned_rubric_uses_the_teachers_points(self):
        reports = reports_for(CORRECT)
        reports[2]["criteria_scores"] = [
            score("C1", 2, "Оба числа прочитаны."),
            score("C2", 8, "Вычисляется сумма."),
        ]
        report, _, _ = self.analyze(
            reports,
            REQUEST + EXTERNAL_RUBRIC_REQUEST,
            [
                {"name": "lab.py", "content": INPUT + CORRECT},
                {"name": "criteria.txt", "content": RUBRIC.lstrip()},
            ],
        )
        self.assertEqual(outcome(report), ("COMPLETE", 10, 10))
        self.assertEqual(report["grading"]["scale"], "teacher")

    def test_cpp_definition_after_an_ordinary_comment_closes_the_gap(self):
        call = "int value = compute(a, b);"
        definition = "int compute(int a, int b) { return a + b; }"
        code = "\n".join((call, "// Определение находится ниже", definition))
        report, _, _ = self.analyze(
            dependency_reports(call, definition), files=[{"name": "lab.cpp", "content": code}],
        )
        self.assertEqual(outcome(report), ("COMPLETE", 5, 5))

    def test_missing_implementation_withholds_grade(self):
        reports = reports_for(CORRECT)
        reports[0]["implementation_refs"] = []
        for report in reports[1:]:
            report["status"] = "UNKNOWN"
            report["main_outcome"] = "undetermined"
            report["main_evidence"]["implementation"] = None
        report, _, _ = self.analyze(reports)
        self.assertEqual(outcome(report), ("UNKNOWN", None, None))
        self.assertIn("missing_implementation", reasons(report))

    def test_invalid_model_json_retries_and_withholds_grade(self):
        answer, callback = self.ask(['{"task":', '{"task":'], REQUEST)
        self.assertEqual(self.model.call_count, 2)
        self.assertIn("Предварительная оценка не выставлена", answer)
        callback.assert_not_called()

    def test_mcp_failure_does_not_block_grading(self):
        task = "Взять первый элемент непустого вектора."
        request = "Проверь лабораторную работу.\nЗадание:\n" + task
        code = "std::vector<int> values{5};\nauto first = values.at(0);"
        self.mcp.side_effect = OSError("Синтетический сбой соединения")
        report, answer, mcp = self.analyze(
            reports_for("values.at(0)", task=task), request,
            files=[{"name": "lab.cpp", "content": code}],
        )
        self.mcp.assert_called_once()
        self.assertEqual(mcp["status"], "error")
        self.assertEqual(mcp["documents"], [])
        self.assertIn("Внешняя документация недоступна", answer)
        self.assertEqual(outcome(report), ("COMPLETE", 5, 5))


class McpFilterTests(unittest.TestCase):
    def test_keeps_only_relevant_official_unique_sources(self):
        url = "https://learn.microsoft.com/cpp/subscripting"
        relevant = {
            "title": "Subscripting",
            "content": "The vector operator[] needs a valid index. at() throws out_of_range.",
            "contentUrl": url,
        }
        raw = json.dumps({"results": [
            {"title": "Maximum size", "content": "Maximum vector size.",
             "contentUrl": "https://learn.microsoft.com/cpp/vector#max_size"},
            relevant,
            relevant,
            {**relevant, "contentUrl": "https://learn.microsoft.com.example/cpp/subscripting"},
        ]})
        actual = agent.parse_mcp_results(raw, "C++ std::vector bounds checking at() and operator[]")
        self.assertEqual([(item["title"], item["url"]) for item in actual], [("Subscripting", url)])
        self.assertGreater(actual[0]["relevance"], 0)


class CommentDependencyKnownDefect(AgentExecutionCase):
    def setUp(self):
        super().setUp()
        call = "int value = compute(a, b);"
        hidden = "int compute(int a, int b) { return a + b; }"
        # C/C++ line splicing makes the following physical line part of the comment.
        code = "\n".join((call, "// Продолжение комментария \\", hidden))
        report, _, _ = self.analyze(
            dependency_reports(call, hidden), files=[{"name": "lab.cpp", "content": code}],
        )
        self.observed = (outcome(report), "missing_material" in reasons(report))

    @unittest.expectedFailure
    def test_v01_comment_continuation_is_not_a_definition(self):
        self.assertEqual(self.observed, (("UNKNOWN", None, None), True))


class ConvertedResultKnownDefect(AgentExecutionCase):
    def setUp(self):
        super().setUp()
        operation = "raw_result = a - b"
        output = "print(calculated_sum)"
        code = INPUT + operation + "\ncalculated_sum = int(raw_result)\n" + output
        reports = reports_for(operation, defect="Знак операции отличается от требуемого.")
        reports[2]["criteria_scores"] = [
            score("C1", 2, "Ввод корректен.", evidence=ref("a = int(input())", SOURCE)),
            score("C2", 8, "Выводится полученное значение.", evidence=ref(output, SOURCE)),
        ]
        report, _, _ = self.analyze(
            reports, REQUEST + RUBRIC, [{"name": "lab.py", "content": code}],
        )
        self.observed = outcome(report)

    @unittest.expectedFailure
    def test_v02_converting_an_incorrect_result_does_not_justify_full_credit(self):
        self.assertIn(self.observed, {("FAILED", 2, 10), ("FAILED", None, None)})


class ExternalRubricKnownDefect(AgentExecutionCase):
    def setUp(self):
        super().setUp()
        report, _, _ = self.analyze(
            reports_for(CORRECT), REQUEST + EXTERNAL_RUBRIC_REQUEST,
            [{"name": "lab.py", "content": INPUT + CORRECT}],
        )
        self.observed = (outcome(report), "rubric_unavailable" in reasons(report))

    @unittest.expectedFailure
    def test_v03_absent_assigned_rubric_does_not_default_to_five_points(self):
        self.assertEqual(self.observed, (("COMPLETE", None, None), True))
