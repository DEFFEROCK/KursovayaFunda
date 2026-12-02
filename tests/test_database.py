import json
import os
import unittest
from contextlib import ExitStack, redirect_stdout
from io import StringIO
from unittest.mock import patch
from uuid import uuid4

import psycopg
from psycopg import sql

import database

# Для тестов можно указать отдельную базу через TEST_DATABASE_URL.
# Каждый тест работает в собственной временной схеме,
# основные данные в схеме public не затрагиваются.

TEST_URL = os.getenv("TEST_DATABASE_URL", database.DATABASE_URL)


def postgres_available():
    try:
        with psycopg.connect(TEST_URL, connect_timeout=3):
            return True
    except psycopg.Error:
        return False


@unittest.skipUnless(
    postgres_available(),
    "PostgreSQL недоступен: проверьте DATABASE_URL или TEST_DATABASE_URL"
)
class DatabaseTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)

        schema = f"labexpert_test_{uuid4().hex[:12]}"
        with psycopg.connect(TEST_URL, autocommit=True) as admin:
            admin.execute(
                sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema))
            )

        def drop_schema():
            with psycopg.connect(TEST_URL, autocommit=True) as admin:
                admin.execute(
                    sql.SQL("DROP SCHEMA {} CASCADE").format(
                        sql.Identifier(schema)
                    )
                )

        self.addCleanup(drop_schema)
        stack.enter_context(patch.object(database, "DATABASE_URL", TEST_URL))
        stack.enter_context(patch.object(database, "_SCHEMA", schema))
        stack.enter_context(redirect_stdout(StringIO()))
        database.init_db()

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

    def test_nul_characters_in_student_files_do_not_break_saving(self):
        chat_id = database.create_chat("NUL")
        database.save_message(
            chat_id, "user", "a\x00b",
            [{"name": "x.c", "content": "int\x00 main(){}"}],
        )
        message = database.load_messages(chat_id)[0]
        self.assertEqual(message["content"], "ab")
        self.assertEqual(message["files"][0]["content"], "int main(){}")

    def test_latest_chat_and_statistics(self):
        self.assertIsNone(database.get_latest_chat())
        first = database.create_chat("Первый")
        second = database.create_chat("Второй")
        database.save_message(first, "user", "Поднимает чат наверх.")
        self.assertEqual(database.get_latest_chat()["id"], first)
        database.rename_chat(second, "Переименованный")
        self.assertEqual(database.get_latest_chat()["id"], second)
        stats = database.get_statistics()
        self.assertEqual(stats["chats"], 2)
        self.assertEqual(stats["messages"], 1)
