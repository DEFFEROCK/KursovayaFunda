import os
import json

from contextlib import contextmanager

import psycopg

from psycopg import sql
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


# ==========================================
# LABEXPERT | GRAPE TEAM
# DATABASE MODULE
# VERSION 1.6 (PostgreSQL)
# ==========================================

# Строка подключения берётся из переменной окружения.
# Формат: postgresql://пользователь:пароль@хост:порт/база

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://labexpert:labexpert@localhost:5432/labexpert"
)

CONNECT_TIMEOUT = 15

# Имя схемы для изолированных тестов.
# В обычной работе None — используется схема public.

_SCHEMA = None


# ==========================================
# DATA CLEANING
# ==========================================

def clean(value):

    # PostgreSQL не принимает символ NUL ни в TEXT,
    # ни в JSONB, а в студенческих файлах он возможен.

    if isinstance(value, str):
        return value.replace("\x00", "")

    if isinstance(value, list):
        return [clean(item) for item in value]

    if isinstance(value, dict):
        return {
            clean(key): clean(item)
            for key, item in value.items()
        }

    return value


# ==========================================
# DATABASE CONNECTION
# ==========================================

@contextmanager
def get_connection():

    options = (
        f"-c search_path={_SCHEMA}"
        if _SCHEMA
        else None
    )

    kwargs = {
        "row_factory": dict_row,
        "connect_timeout": CONNECT_TIMEOUT
    }

    if options:
        kwargs["options"] = options

    # Контекстный менеджер psycopg сам делает commit
    # при успехе, rollback при исключении и закрывает
    # соединение.

    with psycopg.connect(
        DATABASE_URL,
        **kwargs
    ) as connection:

        yield connection


# ==========================================
# DATABASE INITIALIZATION
# ==========================================

def init_db():

    with get_connection() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS chats (

                id BIGINT GENERATED ALWAYS AS IDENTITY
                    PRIMARY KEY,

                title TEXT NOT NULL DEFAULT 'Новый чат',

                created_at TIMESTAMPTZ NOT NULL
                    DEFAULT now(),

                updated_at TIMESTAMPTZ NOT NULL
                    DEFAULT now()
            );


            CREATE TABLE IF NOT EXISTS messages (

                id BIGINT GENERATED ALWAYS AS IDENTITY
                    PRIMARY KEY,

                chat_id BIGINT NOT NULL
                    REFERENCES chats(id)
                    ON DELETE CASCADE,

                role TEXT NOT NULL
                    CHECK (role IN ('user', 'assistant')),

                content TEXT NOT NULL DEFAULT '',

                files JSONB NOT NULL DEFAULT '[]'::jsonb,

                created_at TIMESTAMPTZ NOT NULL
                    DEFAULT now()
            );


            CREATE TABLE IF NOT EXISTS analysis_runs (

                id BIGINT GENERATED ALWAYS AS IDENTITY
                    PRIMARY KEY,

                chat_id BIGINT NOT NULL
                    REFERENCES chats(id)
                    ON DELETE CASCADE,

                model TEXT NOT NULL,

                analyst TEXT,

                evaluator TEXT,

                reviewer TEXT,

                mcp JSONB NOT NULL DEFAULT '{}'::jsonb,

                elapsed_seconds DOUBLE PRECISION NOT NULL
                    DEFAULT 0,

                created_at TIMESTAMPTZ NOT NULL
                    DEFAULT now()
            );


            CREATE INDEX IF NOT EXISTS idx_messages_chat
                ON messages(chat_id, id);


            CREATE INDEX IF NOT EXISTS idx_runs_chat
                ON analysis_runs(chat_id, id);
        """)

    print(
        "[Database] PostgreSQL инициализирована.",
        flush=True
    )


# ==========================================
# CHAT MANAGEMENT
# ==========================================

def create_chat(title="Новый чат"):

    with get_connection() as connection:

        row = connection.execute(
            """
            INSERT INTO chats (title)
            VALUES (%s)
            RETURNING id
            """,
            (clean(title),)
        ).fetchone()

        chat_id = row["id"]

    print(
        f"[Database] Создан чат #{chat_id}",
        flush=True
    )

    return chat_id


def get_chats():

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT *
            FROM chats
            ORDER BY updated_at DESC, id DESC
            """
        ).fetchall()

    return rows


def get_latest_chat():

    with get_connection() as connection:

        return connection.execute(
            """
            SELECT *
            FROM chats
            ORDER BY updated_at DESC, id DESC
            LIMIT 1
            """
        ).fetchone()


def rename_chat(chat_id, title):

    with get_connection() as connection:

        connection.execute(
            """
            UPDATE chats

            SET title = %s,
                updated_at = now()

            WHERE id = %s
            """,
            (clean(title)[:100], chat_id)
        )


def delete_chat(chat_id):

    with get_connection() as connection:

        connection.execute(
            """
            DELETE FROM chats
            WHERE id = %s
            """,
            (chat_id,)
        )

    print(
        f"[Database] Удален чат #{chat_id}",
        flush=True
    )


# ==========================================
# MESSAGE MANAGEMENT
# ==========================================

def save_message(
    chat_id,
    role,
    content,
    files=None
):

    with get_connection() as connection:

        row = connection.execute(
            """
            INSERT INTO messages (
                chat_id,
                role,
                content,
                files
            )

            VALUES (%s, %s, %s, %s)

            RETURNING id
            """,
            (
                chat_id,
                role,
                clean(content or ""),
                Jsonb(clean(files or []))
            )
        ).fetchone()

        message_id = row["id"]

        connection.execute(
            """
            UPDATE chats

            SET updated_at = now()

            WHERE id = %s
            """,
            (chat_id,)
        )

    print(
        f"[Database] Сообщение #{message_id} "
        f"сохранено.",
        flush=True
    )

    return message_id


def load_messages(chat_id):

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT
                role,
                content,
                files

            FROM messages

            WHERE chat_id = %s

            ORDER BY id ASC
            """,
            (chat_id,)
        ).fetchall()

    return [
        {
            "role": row["role"],
            "content": row["content"],
            "files": row["files"]
        }
        for row in rows
    ]


# ==========================================
# ANALYSIS RESULTS
# ==========================================

def save_analysis_run(
    chat_id,
    result
):

    with get_connection() as connection:

        row = connection.execute(
            """
            INSERT INTO analysis_runs (
                chat_id,
                model,
                analyst,
                evaluator,
                reviewer,
                mcp,
                elapsed_seconds
            )

            VALUES (%s, %s, %s, %s, %s, %s, %s)

            RETURNING id
            """,
            (
                chat_id,
                clean(result.get("model", "unknown")),
                clean(result.get("analyst", "")),
                clean(result.get("evaluator", "")),
                clean(result.get("reviewer", "")),
                Jsonb(clean(result.get("mcp") or {})),
                result.get("elapsed_seconds", 0)
            )
        ).fetchone()

        run_id = row["id"]

    print(
        f"[Database] Результат проверки "
        f"#{run_id} сохранен.",
        flush=True
    )

    return run_id


def get_analysis_runs(chat_id):

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT *
            FROM analysis_runs
            WHERE chat_id = %s
            ORDER BY id DESC
            """,
            (chat_id,)
        ).fetchall()

    return rows


# ==========================================
# DATABASE STATISTICS
# ==========================================

def get_statistics():

    with get_connection() as connection:

        row = connection.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM chats)
                    AS chats,

                (SELECT COUNT(*) FROM messages)
                    AS messages,

                (SELECT COUNT(*) FROM analysis_runs)
                    AS runs,

                (SELECT AVG(elapsed_seconds)
                    FROM analysis_runs)
                    AS average_time
            """
        ).fetchone()

    return {
        "chats": row["chats"],
        "messages": row["messages"],
        "analysis_runs": row["runs"],
        "average_analysis_seconds": round(
            row["average_time"] or 0,
            2
        )
    }


# ==========================================
# TEST MODE
# ==========================================

if __name__ == "__main__":

    from uuid import uuid4

    print("=" * 50)
    print("LABEXPERT — DATABASE TEST")
    print("GRAPE TEAM | V1.6 (PostgreSQL)")
    print("=" * 50)

    # Тест идёт в отдельной временной схеме,
    # реальные диалоги в схеме public не затрагиваются.

    test_schema = f"labexpert_test_{uuid4().hex[:12]}"

    with psycopg.connect(
        DATABASE_URL,
        connect_timeout=CONNECT_TIMEOUT,
        autocommit=True
    ) as admin:

        admin.execute(
            sql.SQL("CREATE SCHEMA {}").format(
                sql.Identifier(test_schema)
            )
        )

    _SCHEMA = test_schema

    try:

        init_db()

        chat_id = create_chat("Тестовый диалог")

        save_message(
            chat_id=chat_id,
            role="user",
            content="Проверь лабораторную.",
            files=[
                {
                    "name": "test.py",
                    "content": "print(2 + 2)"
                }
            ]
        )

        save_message(
            chat_id=chat_id,
            role="assistant",
            content="Тестовый ответ LabExpert."
        )

        save_analysis_run(
            chat_id,
            {
                "model": "qwen3:8b",
                "analyst": "Тест Analyst",
                "evaluator": "Тест Evaluator",
                "reviewer": "Тест Reviewer",
                "mcp": {
                    "status": "success"
                },
                "elapsed_seconds": 10.5
            }
        )

        messages = load_messages(chat_id)

        runs = get_analysis_runs(chat_id)

        print("\n--- MESSAGES ---")

        print(
            json.dumps(
                messages,
                ensure_ascii=False,
                indent=2
            )
        )

        print("\n--- ANALYSIS RUNS ---")

        print(
            json.dumps(
                runs,
                ensure_ascii=False,
                indent=2,
                default=str
            )
        )

        print("\n--- STATISTICS ---")

        statistics = get_statistics()

        print(
            json.dumps(
                statistics,
                ensure_ascii=False,
                indent=2
            )
        )

        assert len(messages) == 2

        assert messages[0]["files"][0]["name"] == "test.py"

        assert messages[0]["files"][0]["content"] == "print(2 + 2)"

        assert len(runs) == 1

        assert runs[0]["mcp"]["status"] == "success"

        assert statistics["chats"] == 1

        assert statistics["messages"] == 2

        assert statistics["analysis_runs"] == 1

        assert statistics["average_analysis_seconds"] == 10.5

        assert get_latest_chat()["id"] == chat_id

        rename_chat(chat_id, "Переименованный чат")

        assert get_latest_chat()["title"] == "Переименованный чат"

        delete_chat(chat_id)

        assert load_messages(chat_id) == []

        assert get_analysis_runs(chat_id) == []

        assert get_statistics()["chats"] == 0

        print("\n" + "=" * 50)
        print("[Database] ALL TESTS PASSED")
        print("=" * 50)

    finally:

        _SCHEMA = None

        with psycopg.connect(
            DATABASE_URL,
            connect_timeout=CONNECT_TIMEOUT,
            autocommit=True
        ) as admin:

            admin.execute(
                sql.SQL("DROP SCHEMA {} CASCADE").format(
                    sql.Identifier(test_schema)
                )
            )
