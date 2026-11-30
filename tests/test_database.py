import json
import unittest
from contextlib import ExitStack, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import database


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        directory = stack.enter_context(TemporaryDirectory(prefix="labexpert-tests-"))
        path = Path(directory) / "test.sqlite"
        stack.enter_context(patch.object(database, "DB_PATH", path))
        stack.enter_context(redirect_stdout(StringIO()))
        database.init_db()
        self.assertTrue(path.is_file())

    def test_round_trip_messages_with_attachments_and_analysis(self):
        chat_id = database.create_chat("Синтетическая лабораторная")
        attachment = {"name": "sample.py", "content": "print(1)"}
        review = json.dumps({"status": "COMPLETE", "grading": {"earned": 5, "maximum": 5}})
        mcp = {"status": "skipped", "documents": []}

        database.save_message(chat_id, "user", "Проверь пример.", [attachment])
        database.save_message(chat_id, "assistant", "Предварительная оценка 5/5.")
        database.save_analysis_run(
            chat_id,
            {"model": "qwen3:8b", "reviewer": review, "mcp": mcp, "elapsed_seconds": 0.25},
        )

        self.assertEqual(database.load_messages(chat_id), [
            {"role": "user", "content": "Проверь пример.", "files": [attachment]},
            {"role": "assistant", "content": "Предварительная оценка 5/5.", "files": []},
        ])
        runs = database.get_analysis_runs(chat_id)
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0]["model"], "qwen3:8b")
        self.assertEqual(runs[0]["reviewer"], review)
        self.assertEqual(runs[0]["mcp"], mcp)
        self.assertEqual(runs[0]["elapsed_seconds"], 0.25)

    def test_deleting_a_chat_cascades_to_its_messages_and_analyses(self):
        removed = database.create_chat("Удаляемый чат")
        retained = database.create_chat("Отдельный чат")
        database.save_message(removed, "user", "Синтетическое сообщение.")
        database.save_analysis_run(removed, {"model": "qwen3:8b"})
        database.save_message(retained, "user", "Сохранённое сообщение.")

        database.delete_chat(removed)

        self.assertEqual(database.load_messages(removed), [])
        self.assertEqual(database.get_analysis_runs(removed), [])
        self.assertEqual([chat["id"] for chat in database.get_chats()], [retained])
        self.assertEqual(len(database.load_messages(retained)), 1)
