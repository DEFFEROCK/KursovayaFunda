import sqlite3
import json

from pathlib import Path
from contextlib import contextmanager


# ==========================================
# LABEXPERT | GRAPE TEAM
# DATABASE MODULE
# VERSION 1.5
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

DB_PATH = BASE_DIR / "labexpert.db"


# ==========================================
# DATABASE CONNECTION
# ==========================================

@contextmanager
def get_connection():

    connection = sqlite3.connect(
        DB_PATH,
        timeout=15
    )

    connection.row_factory = sqlite3.Row

    try:

        connection.execute(
            "PRAGMA foreign_keys = ON"
        )

        yield connection

        connection.commit()

    except Exception:

        connection.rollback()

        raise

    finally:

        connection.close()


# ==========================================
# DATABASE INITIALIZATION
# ==========================================

def init_db():

    with get_connection() as connection:

        connection.execute(
            "PRAGMA journal_mode = WAL"
        )

        connection.executescript("""
            CREATE TABLE IF NOT EXISTS chats (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                title TEXT NOT NULL DEFAULT 'Новый чат',

                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                updated_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP
            );


            CREATE TABLE IF NOT EXISTS messages (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                chat_id INTEGER NOT NULL,

                role TEXT NOT NULL
                    CHECK(role IN ('user', 'assistant')),

                content TEXT NOT NULL DEFAULT '',

                files_json TEXT NOT NULL DEFAULT '[]',

                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (chat_id)
                    REFERENCES chats(id)
                    ON DELETE CASCADE
            );


            CREATE TABLE IF NOT EXISTS analysis_runs (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                chat_id INTEGER NOT NULL,

                model TEXT NOT NULL,

                analyst TEXT,

                evaluator TEXT,

                reviewer TEXT,

                mcp_json TEXT NOT NULL DEFAULT '{}',

                elapsed_seconds REAL NOT NULL DEFAULT 0,

                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (chat_id)
                    REFERENCES chats(id)
                    ON DELETE CASCADE
            );


            CREATE INDEX IF NOT EXISTS idx_messages_chat
                ON messages(chat_id, id);


            CREATE INDEX IF NOT EXISTS idx_runs_chat
                ON analysis_runs(chat_id, id);

        """)

    print(
        "[Database] SQLite инициализирована.",
        flush=True
    )


# ==========================================
# CHAT MANAGEMENT
# ==========================================

def create_chat(title="Новый чат"):

    with get_connection() as connection:

        cursor = connection.execute(
            """
            INSERT INTO chats (title)
            VALUES (?)
            """,
            (title,)
        )

        chat_id = cursor.lastrowid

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

    return [dict(row) for row in rows]


def get_latest_chat():

    chats = get_chats()

    if not chats:
        return None

    return chats[0]


def rename_chat(chat_id, title):

    with get_connection() as connection:

        connection.execute(
            """
            UPDATE chats

            SET title = ?,
                updated_at = CURRENT_TIMESTAMP

            WHERE id = ?
            """,
            (title[:100], chat_id)
        )


def delete_chat(chat_id):

    with get_connection() as connection:

        connection.execute(
            """
            DELETE FROM chats
            WHERE id = ?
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

    files_json = json.dumps(
        files or [],
        ensure_ascii=False
    )

    with get_connection() as connection:

        cursor = connection.execute(
            """
            INSERT INTO messages (
                chat_id,
                role,
                content,
                files_json
            )

            VALUES (?, ?, ?, ?)
            """,
            (
                chat_id,
                role,
                content or "",
                files_json
            )
        )

        message_id = cursor.lastrowid

        connection.execute(
            """
            UPDATE chats

            SET updated_at = CURRENT_TIMESTAMP

            WHERE id = ?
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
                files_json

            FROM messages

            WHERE chat_id = ?

            ORDER BY id ASC
            """,
            (chat_id,)
        ).fetchall()

    messages = []

    for row in rows:

        messages.append({
            "role": row["role"],
            "content": row["content"],
            "files": json.loads(
                row["files_json"]
            )
        })

    return messages


# ==========================================
# ANALYSIS RESULTS
# ==========================================

def save_analysis_run(
    chat_id,
    result
):

    mcp_json = json.dumps(
        result.get("mcp") or {},
        ensure_ascii=False
    )

    with get_connection() as connection:

        cursor = connection.execute(
            """
            INSERT INTO analysis_runs (
                chat_id,
                model,
                analyst,
                evaluator,
                reviewer,
                mcp_json,
                elapsed_seconds
            )

            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                chat_id,
                result.get("model", "unknown"),
                result.get("analyst", ""),
                result.get("evaluator", ""),
                result.get("reviewer", ""),
                mcp_json,
                result.get("elapsed_seconds", 0)
            )
        )

        run_id = cursor.lastrowid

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
            WHERE chat_id = ?
            ORDER BY id DESC
            """,
            (chat_id,)
        ).fetchall()

    results = []

    for row in rows:

        result = dict(row)

        result["mcp"] = json.loads(
            result.pop("mcp_json")
        )

        results.append(result)

    return results


# ==========================================
# DATABASE STATISTICS
# ==========================================

def get_statistics():

    with get_connection() as connection:

        chats = connection.execute(
            "SELECT COUNT(*) FROM chats"
        ).fetchone()[0]

        messages = connection.execute(
            "SELECT COUNT(*) FROM messages"
        ).fetchone()[0]

        runs = connection.execute(
            "SELECT COUNT(*) FROM analysis_runs"
        ).fetchone()[0]

        average_time = connection.execute(
            """
            SELECT AVG(elapsed_seconds)
            FROM analysis_runs
            """
        ).fetchone()[0]

    return {
        "chats": chats,
        "messages": messages,
        "analysis_runs": runs,
        "average_analysis_seconds": round(
            average_time or 0,
            2
        )
    }


# ==========================================
# TEST MODE
# ==========================================

if __name__ == "__main__":

    from tempfile import TemporaryDirectory

    print("=" * 50)
    print("LABEXPERT — DATABASE TEST")
    print("GRAPE TEAM | V1.5")
    print("=" * 50)

    # Тестируем отдельную временную базу,
    # не затрагивая реальные диалоги.

    with TemporaryDirectory() as directory:

        DB_PATH = Path(directory) / "test.db"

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
                indent=2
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
