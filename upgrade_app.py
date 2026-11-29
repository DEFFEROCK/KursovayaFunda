from pathlib import Path
import shutil
import ast

path = Path(__file__).resolve().parent / "app.py"
backup = path.with_name("app_v13_backup.py")

source = path.read_text(encoding="utf-8")


def replace(old, new):
    global source

    if source.count(old) != 1:
        raise RuntimeError(
            f"Не найден уникальный блок:\n{old}"
        )

    source = source.replace(old, new, 1)


# ==========================================
# VERSION
# ==========================================

replace(
    "# VERSION 1.3",
    "# VERSION 1.5"
)


# ==========================================
# DATABASE IMPORTS
# ==========================================

replace(
    "from agent import ask_agent",
    """from agent import ask_agent

from database import (
    init_db,
    create_chat,
    get_latest_chat,
    load_messages,
    save_message,
    save_analysis_run,
    rename_chat
)"""
)


# ==========================================
# SESSION STATE
# ==========================================

replace(
    '''if "messages" not in st.session_state:

    st.session_state.messages = []''',

    '''if "chat_id" not in st.session_state:

    init_db()

    latest_chat = get_latest_chat()

    if latest_chat is None:
        st.session_state.chat_id = create_chat()
    else:
        st.session_state.chat_id = latest_chat["id"]

    st.session_state.messages = load_messages(
        st.session_state.chat_id
    )'''
)


# ==========================================
# NEW CHAT
# ==========================================

replace(
    '''        st.session_state.messages = []

        st.rerun()''',

    '''        st.session_state.chat_id = create_chat()

        st.session_state.messages = []

        st.rerun()'''
)


# ==========================================
# MCP PROGRESS
# ==========================================

replace(
    '''        # Быстрый ответ''',

    '''        # Внешняя документация MCP

        if "[MCP]" in message:

            if "Поиск" in message:

                title = (
                    "Получаю документацию Microsoft Learn"
                )

            elif "кеш" in message.lower():

                title = (
                    "Использую сохраненную документацию"
                )

            elif "Получено документов" in message:

                title = "Документация получена"

            elif "Ошибка" in message:

                title = "Продолжаю локальную проверку"

        # Быстрый ответ'''
)


# ==========================================
# SAVE USER MESSAGE
# ==========================================

replace(
    '''        st.session_state.messages.append(
            user_message
        )''',

    '''        save_message(
            chat_id=st.session_state.chat_id,
            role="user",
            content=user_text,
            files=uploaded_files
        )

        if not st.session_state.messages:

            title = user_text.strip()[:60]

            if not title:
                title = "Проверка лабораторной работы"

            rename_chat(
                st.session_state.chat_id,
                title
            )

        st.session_state.messages.append(
            user_message
        )'''
)


# ==========================================
# ANALYSIS RESULTS
# ==========================================

replace(
    '''                progress_callback=progress_callback
            )''',

    '''                progress_callback=progress_callback,
                result_callback=lambda result: save_analysis_run(
                    st.session_state.chat_id,
                    result
                )
            )'''
)


# ==========================================
# SAVE ASSISTANT MESSAGE
# ==========================================

replace(
    '''    # Сохраняем ответ в истории текущей сессии''',

    '''    # Сохраняем ответ в SQLite

    save_message(
        chat_id=st.session_state.chat_id,
        role="assistant",
        content=response
    )

    # Сохраняем ответ в истории текущей сессии'''
)


# ==========================================
# VALIDATION AND SAVE
# ==========================================

ast.parse(source)

if backup.exists():
    raise FileExistsError(
        f"Резервная копия уже существует: {backup.name}"
    )

shutil.copy2(path, backup)

path.write_text(
    source,
    encoding="utf-8"
)

print("=" * 50)
print("LABEXPERT | GRAPE TEAM")
print("APP UPGRADE: V1.3 -> V1.5")
print("=" * 50)

print("[Upgrade] SQLite connected")
print("[Upgrade] Chat persistence enabled")
print("[Upgrade] File persistence enabled")
print("[Upgrade] Analysis persistence enabled")
print("[Upgrade] MCP progress enabled")
print("[Upgrade] Original CSS preserved")
print("[Upgrade] Python syntax validated")
print(f"[Upgrade] Backup: {backup.name}")

print("=" * 50)
print("[Upgrade] SUCCESS")
print("=" * 50)
