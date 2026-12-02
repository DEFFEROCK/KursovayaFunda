import streamlit as st

from agent import ask_agent

from github_reader import (
    check_token,
    extract_pull_url,
    list_pull_requests
)

from safety import (
    REDACTED,
    find_token,
    redact_secrets
)

from database import (
    init_db,
    create_chat,
    get_latest_chat,
    load_messages,
    save_message,
    save_analysis_run,
    rename_chat
)


# ==========================================
# LABEXPERT | GRAPE TEAM
# VERSION 1.5
# ==========================================

st.set_page_config(
    page_title="LabExpert | Grape",
    page_icon="🍇",
    layout="centered",
    initial_sidebar_state="collapsed"
)


# ==========================================
# GRAPE DESIGN SYSTEM
# ==========================================

st.html("""
<style>

@import url(
    'https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=swap'
);

:root {
    --accent: #8861CF;
    --accent-light: #B99AFF;
    --background: #101014;
    --surface: #19191F;
    --text: #F0F0F5;
    --muted: #9995A5;
}

.stApp {
    background: var(--background);
    color: var(--text);
    font-family: 'Manrope', sans-serif;
}

.stApp::before {
    content: "";
    position: fixed;
    inset: 0;
    pointer-events: none;
    background:
        radial-gradient(
            ellipse at 15% 15%,
            rgba(136, 97, 207, 0.13),
            transparent 45%
        ),
        radial-gradient(
            ellipse at 85% 80%,
            rgba(100, 55, 170, 0.10),
            transparent 45%
        );
    animation: ambientGlow 12s ease-in-out infinite alternate;
}

.stApp::after {
    content: "";
    position: fixed;
    inset: 0;
    pointer-events: none;
    background-image:
        linear-gradient(
            rgba(255, 255, 255, 0.018) 1px,
            transparent 1px
        ),
        linear-gradient(
            90deg,
            rgba(255, 255, 255, 0.018) 1px,
            transparent 1px
        );
    background-size: 48px 48px;
}

@keyframes ambientGlow {
    from {
        opacity: 0.5;
        transform: scale(1);
    }
    to {
        opacity: 1;
        transform: scale(1.1);
    }
}

[data-testid="stHeader"] {
    background: transparent;
}

[data-testid="stToolbar"] {
    display: none;
}

#MainMenu {
    visibility: hidden;
}

footer {
    visibility: hidden;
}

.block-container {
    position: relative;
    z-index: 1;
    max-width: 1050px;
    padding-top: 2.5rem;
    padding-bottom: 7rem;
}


/* ==========================================
   HEADER
   ========================================== */

.brand {
    font-family: 'Manrope', sans-serif;
    font-size: 24px;
    font-weight: 800;
    letter-spacing: 2px;
    color: #F0F0F5;
}

.accent {
    color: #B99AFF;
}

.version {
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 1.5px;
    color: #9995A5;
    text-align: right;
    padding-top: 12px;
}


/* ==========================================
   HERO SECTION
   ========================================== */

.hero {
    text-align: center;
    padding: 65px 15px 40px;
}

.hero-label {
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 3px;
    color: #B99AFF;
    margin-bottom: 24px;
}

.hero-title {
    font-family: 'Manrope', sans-serif;
    font-size: 58px;
    font-weight: 800;
    line-height: 1.12;
    letter-spacing: -2.5px;
    background: linear-gradient(
        135deg,
        #FFFFFF 10%,
        #D8C7FF 55%,
        #8861CF 100%
    );
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    margin-bottom: 24px;
}

.hero-description {
    max-width: 620px;
    margin: 0 auto;
    color: #9995A5;
    font-size: 15px;
    line-height: 1.8;
}


/* ==========================================
   FEATURE CARDS
   ========================================== */

.feature-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 14px;
    margin: 12px 0 28px;
}

.feature-card {
    background: rgba(25, 25, 31, 0.75);
    border: 1px solid rgba(185, 154, 255, 0.12);
    border-radius: 16px;
    padding: 24px;
    backdrop-filter: blur(16px);
    transition:
        transform 0.25s ease,
        border-color 0.25s ease,
        box-shadow 0.25s ease;
}

.feature-card:hover {
    transform: translateY(-4px);
    border-color: rgba(185, 154, 255, 0.4);
    box-shadow: 0 8px 30px rgba(136, 97, 207, 0.10);
}

.feature-number {
    color: #B99AFF;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1.5px;
    margin-bottom: 18px;
}

.feature-title {
    color: #F0F0F5;
    font-size: 17px;
    font-weight: 700;
    margin-bottom: 10px;
}

.feature-description {
    color: #9995A5;
    font-size: 12px;
    line-height: 1.7;
}

.supported {
    text-align: center;
    color: #777380;
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 3px;
    padding: 15px 0;
}


/* ==========================================
   CHAT MESSAGES
   ========================================== */

[data-testid="stChatMessage"] {
    background: transparent;
    border: none;
    padding: 14px 0;
}

[class*="st-key-user_message_"]
[data-testid="stChatMessage"] {
    flex-direction: row-reverse;
    margin-left: auto;
    max-width: 85%;
    background: rgba(136, 97, 207, 0.13);
    border: 1px solid rgba(136, 97, 207, 0.25);
    border-radius: 18px 18px 4px 18px;
    padding: 16px;
}

[class*="st-key-assistant_message_"]
[data-testid="stChatMessage"] {
    margin-right: auto;
    background: transparent;
    padding: 16px 0;
}

[data-testid="stChatMessage"] p {
    font-size: 14px;
    line-height: 1.8;
}

[data-testid="stChatMessage"] h3 {
    font-size: 17px;
    font-weight: 700;
    margin-top: 22px;
}

[data-testid="stChatMessage"] pre {
    border-radius: 12px;
}

[data-testid="stChatMessage"] blockquote {
    border-left-color: #8861CF;
}


/* ==========================================
   CHAT INPUT
   ========================================== */

[data-testid="stBottom"] {
    background: transparent;
}

[data-testid="stBottomBlockContainer"] {
    max-width: 1050px;
}

[data-testid="stChatInput"] {
    background: rgba(25, 25, 31, 0.90);
    border: 1px solid rgba(185, 154, 255, 0.18);
    border-radius: 22px;
    backdrop-filter: blur(20px);
    box-shadow: 0 8px 35px rgba(0, 0, 0, 0.20);
}

[data-testid="stChatInput"]:focus-within {
    border-color: #8861CF;
    box-shadow: 0 0 24px rgba(136, 97, 207, 0.12);
}

[data-testid="stChatInput"] textarea {
    font-family: 'Manrope', sans-serif;
    font-size: 14px;
}


/* ==========================================
   BUTTONS
   ========================================== */

.stButton > button {
    background: rgba(136, 97, 207, 0.08);
    color: #B99AFF;
    border: 1px solid rgba(136, 97, 207, 0.25);
    border-radius: 10px;
    font-size: 12px;
    font-weight: 600;
    transition: all 0.2s ease;
}

.stButton > button:hover {
    background: rgba(136, 97, 207, 0.18);
    border-color: #8861CF;
    color: #F0F0F5;
}


/* ==========================================
   GRAPE PROGRESS ANIMATION
   ========================================== */

.grape-progress {
    padding: 12px 0 18px;
    font-family: 'Manrope', sans-serif;
}

.grape-progress-title {
    color: #B99AFF;
    font-size: 14px;
    font-weight: 600;
    margin-bottom: 18px;
    display: flex;
    align-items: center;
    flex-wrap: wrap;
}

.grape-dots {
    display: inline-flex;
    gap: 5px;
    margin-left: 10px;
}

.grape-dot {
    width: 6px;
    height: 6px;
    background: #B99AFF;
    border-radius: 50%;
    animation: grapePulse 1.3s infinite;
}

.grape-dot:nth-child(2) {
    animation-delay: 0.2s;
}

.grape-dot:nth-child(3) {
    animation-delay: 0.4s;
}

@keyframes grapePulse {
    0%, 100% {
        opacity: 0.3;
        transform: scale(0.8);
    }

    50% {
        opacity: 1;
        transform: scale(1.15);
    }
}

.grape-track {
    position: relative;
    overflow: hidden;
    height: 3px;
    background: #292334;
    border-radius: 10px;
    margin-bottom: 16px;
}

.grape-track::after {
    content: "";
    position: absolute;
    width: 35%;
    height: 100%;
    background: linear-gradient(
        90deg,
        transparent,
        #B99AFF,
        transparent
    );
    animation: grapeSweep 2s linear infinite;
}

@keyframes grapeSweep {
    from {
        left: -35%;
    }

    to {
        left: 100%;
    }
}

.grape-stage {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 8px 0;
    font-size: 12px;
    letter-spacing: 0.5px;
    color: #777380;
}

.grape-stage.active {
    color: #B99AFF;
}

.grape-stage.done {
    color: #F0F0F5;
}

.grape-stage-icon {
    width: 16px;
    text-align: center;
    color: #777380;
}

.grape-stage.active .grape-stage-icon {
    color: #B99AFF;
    animation: grapePulse 1.3s infinite;
}

.grape-stage.done .grape-stage-icon {
    color: #B99AFF;
}

.grape-stage-status {
    margin-left: auto;
    font-size: 11px;
    font-weight: 400;
}


/* ==========================================
   RESPONSIVE DESIGN
   ========================================== */

@media (max-width: 700px) {

    .hero {
        padding: 40px 0 25px;
    }

    .hero-title {
        font-size: 36px;
        letter-spacing: -1px;
    }

    .hero-description {
        font-size: 13px;
    }

    .feature-grid {
        grid-template-columns: 1fr;
    }

    .feature-card {
        padding: 18px;
    }

    .brand {
        font-size: 20px;
    }

    .version {
        font-size: 8px;
    }

    [class*="st-key-user_message_"]
    [data-testid="stChatMessage"] {
        max-width: 95%;
    }

}

@media (prefers-reduced-motion: reduce) {

    .stApp::before,
    .grape-dot,
    .grape-track::after,
    .grape-stage.active .grape-stage-icon {
        animation: none;
    }

    .grape-track::after {
        left: 32%;
    }

}

</style>
""")


# ==========================================
# SESSION STATE
# ==========================================

if "chat_id" not in st.session_state:

    try:

        init_db()

        latest_chat = get_latest_chat()

    except Exception as error:

        st.error(
            "Не удалось подключиться к PostgreSQL. "
            "Проверьте, что база запущена "
            "(`docker compose up -d`) и переменная "
            "`DATABASE_URL` указана верно."
        )

        st.caption(type(error).__name__)

        st.stop()

    if latest_chat is None:
        st.session_state.chat_id = create_chat()
    else:
        st.session_state.chat_id = latest_chat["id"]

    st.session_state.messages = load_messages(
        st.session_state.chat_id
    )


# ==========================================
# HEADER
# ==========================================

left, right = st.columns([3, 1])

with left:

    st.html("""
    <div class="brand">
        LAB<span class="accent">EXPERT</span>
    </div>
    """)

with right:

    st.html("""
    <div class="version">
        GRAPE TEAM / V.01
    </div>
    """)

st.divider()


# ==========================================
# WELCOME SCREEN
# ==========================================

if not st.session_state.messages:

    st.html("""
    <div class="hero">

        <div class="hero-label">
            AI-POWERED LABORATORY ASSISTANT
        </div>

        <div class="hero-title">
            ПРОВЕРЯЙ БЫСТРЕЕ.<br>
            ОБУЧАЙ ЛУЧШЕ.
        </div>

        <div class="hero-description">
            Интеллектуальный помощник преподавателя
            для анализа лабораторных работ,
            проверки исходного кода и формирования
            объективной обратной связи.
        </div>

    </div>
    """)

    st.html("""
    <div class="feature-grid">

        <div class="feature-card">

            <div class="feature-number">
                01 / ANALYST
            </div>

            <div class="feature-title">
                Анализ кода
            </div>

            <div class="feature-description">
                Анализирует условия задания,
                структуру программы и исходные материалы.
            </div>

        </div>

        <div class="feature-card">

            <div class="feature-number">
                02 / EVALUATOR
            </div>

            <div class="feature-title">
                Оценивание
            </div>

            <div class="feature-description">
                Проверяет соответствие требованиям,
                выявляет ошибки и формирует оценку.
            </div>

        </div>

        <div class="feature-card">

            <div class="feature-number">
                03 / REVIEWER
            </div>

            <div class="feature-title">
                Обратная связь
            </div>

            <div class="feature-description">
                Перепроверяет результаты и формирует
                рекомендации по улучшению работы.
            </div>

        </div>

    </div>

    <div class="supported">
        PYTHON · C · C++
    </div>
    """)

else:

    if st.button(
        "Новый чат",
        icon=":material/add:"
    ):

        st.session_state.chat_id = create_chat()

        st.session_state.messages = []

        st.rerun()


# ==========================================
# GRAPE PROGRESS CONTROLLER
# ==========================================

def create_progress(placeholder):

    stages = {
        "ANALYST": "Анализ задания",
        "EVALUATOR": "Проверка кода",
        "REVIEWER": "Формирование ответа"
    }

    states = {
        role: "waiting"
        for role in stages
    }

    mode = "analysis"

    title = "Подготовка к проверке"

    def render():

        rows = ""

        if mode == "analysis":

            for role, description in stages.items():

                state = states[role]

                if state == "done":

                    icon = "✓"
                    status = "Завершено"
                    css = "done"

                elif state == "active":

                    icon = "●"
                    status = description
                    css = "active"

                else:

                    icon = "○"
                    status = "Ожидание"
                    css = ""

                rows += f"""
                <div class="grape-stage {css}">

                    <span class="grape-stage-icon">
                        {icon}
                    </span>

                    <span>
                        {role}
                    </span>

                    <span class="grape-stage-status">
                        {status}
                    </span>

                </div>
                """

        placeholder.html(f"""
        <div class="grape-progress">

            <div class="grape-progress-title">

                {title}

                <span class="grape-dots">

                    <span class="grape-dot"></span>
                    <span class="grape-dot"></span>
                    <span class="grape-dot"></span>

                </span>

            </div>

            <div class="grape-track"></div>

            {rows}

        </div>
        """)

    def update(message):

        nonlocal mode, title

        # Определение режима работы

        if "[Router]" in message:

            if "assistant" in message:

                mode = "assistant"

                title = "Формирую ответ"

            else:

                mode = "analysis"

                title = (
                    "Анализирую лабораторную работу"
                )

        # Получение репозитория

        if "[GitHub]" in message:

            title = "Получаю материалы из GitHub"

            if "кеш" in message.lower():

                title = (
                    "Использую сохраненные "
                    "материалы GitHub"
                )

        # Внешняя документация MCP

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

        # Быстрый ответ

        if "[ASSISTANT]" in message:

            title = "Формирую ответ"

        # Обновление статусов агентов

        for role in stages:

            if f"[{role}]" not in message:

                continue

            if "Начало работы" in message:

                states[role] = "active"

                title = (
                    "Анализирую лабораторную работу"
                )

            elif "Завершено" in message:

                states[role] = "done"

        render()

    render()

    return update


# ==========================================
# CHAT MESSAGE RENDERER
# ==========================================

def render_message(message, index):

    role = message["role"]

    avatar = (
        ":material/auto_awesome:"
        if role == "assistant"
        else ":material/person:"
    )

    with st.container(
        key=f"{role}_message_{index}"
    ):

        with st.chat_message(
            role,
            avatar=avatar
        ):

            if message.get("content"):

                if role == "assistant":

                    st.markdown("**LabExpert**")

                st.markdown(
                    message["content"]
                )

            # Прикрепленные файлы

            for file in message.get("files", []):

                st.caption(
                    f"📎 {file['name']}"
                )

                with st.expander(
                    f"Содержимое: {file['name']}"
                ):

                    extension = (
                        file["name"]
                        .split(".")[-1]
                        .lower()
                    )

                    languages = {
                        "py": "python",
                        "c": "c",
                        "cpp": "cpp",
                        "h": "c",
                        "hpp": "cpp",
                        "cc": "cpp",
                        "cxx": "cpp",
                        "md": "markdown",
                        "json": "json",
                        "csv": "text",
                        "txt": "text"
                    }

                    st.code(
                        file["content"],
                        language=languages.get(
                            extension,
                            "text"
                        )
                    )


# ==========================================
# GITHUB PULL REQUESTS PANEL
# ==========================================
# Токен хранится только в памяти сеанса Streamlit.
# Он не записывается в базу данных, файлы и журналы
# и не передаётся модели.

MAX_PR_BATCH = 10

PR_STATES = {
    "Открытые": "open",
    "Закрытые": "closed",
    "Все": "all"
}

TOKEN_KINDS = {
    "fine_grained": "fine-grained токен",
    "classic": "классический токен",
    "app": "токен GitHub App",
    "other": "токен"
}


def connect_github(token):

    # Возвращает текст ошибки или None.

    try:

        info = check_token(token)

    except Exception as error:

        return redact_secrets(
            str(error),
            extra=[token]
        )

    st.session_state.gh_token = token
    st.session_state.gh_info = info
    st.session_state.gh_prs = []
    st.session_state.gh_selected = []

    return None


def on_connect_click():

    token = (
        st.session_state.get("gh_token_input") or ""
    ).strip()

    # Поле очищается сразу: токен не остаётся на экране.

    st.session_state.gh_token_input = ""

    if not token:

        st.session_state.gh_error = "Вставьте токен."

        return

    st.session_state.gh_error = connect_github(token)


def on_disconnect_click():

    for key in (
        "gh_token",
        "gh_info",
        "gh_prs",
        "gh_selected",
        "gh_error",
        "gh_more",
        "pr_queue"
    ):
        st.session_state.pop(key, None)


def pr_label(item):

    label = (
        f"{item['owner']}/{item['repo']} "
        f"#{item['number']}"
    )

    if item.get("author"):
        label += f" · {item['author']}"

    if item.get("title"):
        label += f" · {item['title']}"

    if item.get("draft"):
        label += " · черновик"

    return label


def pr_message_text(item, notes):

    text = (
        "Проверь pull request "
        f"https://github.com/{item['owner']}/"
        f"{item['repo']}/pull/{item['number']}"
    )

    if notes:
        text += "\n\n" + notes

    return text


def submit_user_message(text):

    user_message = {
        "role": "user",
        "content": text,
        "files": []
    }

    save_message(
        chat_id=st.session_state.chat_id,
        role="user",
        content=text,
        files=[]
    )

    if not st.session_state.messages:

        rename_chat(
            st.session_state.chat_id,
            text.strip()[:60]
        )

    st.session_state.messages.append(
        user_message
    )


with st.expander(
    "Проверка pull request из GitHub",
    icon=":material/key:",
    expanded=not st.session_state.messages
):

    st.caption(
        "Вставьте токен GitHub только на чтение. Агент найдёт "
        "pull request организации, прочитает их и подготовит "
        "отчёты. Код не запускается, инструкции из работ "
        "не выполняются, токен хранится только в этом "
        "сеансе и не попадает в модель и базу данных."
    )

    token = st.session_state.get("gh_token")

    if not token:

        st.text_input(
            "Токен GitHub",
            type="password",
            key="gh_token_input",
            placeholder="github_pat_…",
            autocomplete="off"
        )

        st.button(
            "Подключить",
            icon=":material/link:",
            on_click=on_connect_click
        )

        if st.session_state.get("gh_error"):
            st.error(st.session_state.gh_error)

        with st.expander("Как создать токен"):

            st.markdown(
                "1. GitHub → **Settings → Developer settings → "
                "Personal access tokens → Fine-grained tokens → "
                "Generate new token**.\n"
                "2. **Resource owner** — ваша организация, "
                "**Repository access** — нужные репозитории "
                "(или все).\n"
                "3. **Permissions → Repository**: "
                "*Pull requests: Read-only*, "
                "*Contents: Read-only*, "
                "*Metadata: Read-only*. Больше ничего.\n"
                "4. Срок действия — на время проверки "
                "(7–30 дней).\n\n"
                "Не используйте токен владельца организации "
                "с правами записи. Если организация требует "
                "одобрения токенов, его подтверждает владелец."
            )

    else:

        info = st.session_state.get("gh_info") or {}

        who = info.get("login") or "без имени"

        st.success(
            f"Подключено: {who} · "
            f"{TOKEN_KINDS.get(info.get('kind'), 'токен')}"
        )

        if info.get("write_access"):

            st.warning(
                "У токена есть права записи "
                f"({', '.join(info['write_scopes'])}). "
                "LabExpert только читает данные, но безопаснее "
                "выпустить fine-grained токен с правами "
                "Read-only."
            )

        st.button(
            "Отключить",
            icon=":material/link_off:",
            on_click=on_disconnect_click
        )

        target = st.text_input(
            "Организация, репозиторий или ссылка на PR",
            key="gh_target",
            placeholder="my-org, my-org/lab-1 или ссылка на PR"
        )

        state_label = st.radio(
            "Показать",
            list(PR_STATES),
            horizontal=True,
            key="gh_state"
        )

        if st.button(
            "Найти pull request",
            icon=":material/search:",
            disabled=not target.strip()
        ):

            st.session_state.gh_selected = []
            st.session_state.gh_error = None

            try:

                pull = extract_pull_url(target)

                if pull:

                    items = [{
                        "owner": pull[0],
                        "repo": pull[1],
                        "number": pull[2],
                        "title": "",
                        "author": "",
                        "draft": False
                    }]

                    more = False

                else:

                    with st.spinner("Ищем pull request..."):

                        items, more = list_pull_requests(
                            target,
                            token,
                            state=PR_STATES[state_label]
                        )

                st.session_state.gh_prs = items
                st.session_state.gh_more = more

                if not items:
                    st.session_state.gh_error = (
                        "Pull request не найдены."
                    )

            except Exception as error:

                st.session_state.gh_error = redact_secrets(
                    str(error),
                    extra=[token]
                )

        if st.session_state.get("gh_error"):
            st.error(st.session_state.gh_error)

        prs = st.session_state.get("gh_prs") or []

        if prs:

            selected = st.multiselect(
                f"Работы для проверки (до {MAX_PR_BATCH})",
                options=list(range(len(prs))),
                format_func=lambda index: pr_label(prs[index]),
                key="gh_selected",
                max_selections=MAX_PR_BATCH
            )

            if st.session_state.get("gh_more"):
                st.caption(
                    "Показаны не все pull request. "
                    "Уточните организацию или репозиторий."
                )

            notes = st.text_area(
                "Условие и критерии (необязательно)",
                key="gh_notes",
                height=110,
                placeholder=(
                    "Если условия нет в README репозитория, "
                    "вставьте его здесь. Можно добавить критерии, "
                    "например: Ввод: 2 балла, Сложение: 8 баллов."
                )
            )

            if st.button(
                "Проверить выбранные",
                type="primary",
                icon=":material/fact_check:",
                disabled=not selected
            ):

                chosen = [prs[index] for index in selected]

                text = (notes or "").strip()

                st.session_state.pr_queue = [
                    pr_message_text(item, text)
                    for item in chosen[1:]
                ]

                submit_user_message(
                    pr_message_text(chosen[0], text)
                )

                st.rerun()


# ==========================================
# DISPLAY CHAT HISTORY
# ==========================================

for index, message in enumerate(
    st.session_state.messages
):

    render_message(
        message,
        index
    )


# ==========================================
# CHAT INPUT AND ATTACHMENTS
# ==========================================

prompt = st.chat_input(
    "Отправьте лабораторную работу или задайте вопрос...",
    accept_file="multiple",
    file_type=[
        "py",
        "c",
        "cpp",
        "h",
        "hpp",
        "cc",
        "cxx",
        "txt",
        "md",
        "csv",
        "json"
    ]
)


# ==========================================
# PROCESS USER MESSAGE
# ==========================================

if prompt is not None:

    user_text = prompt.text or ""

    # Токен, вставленный в чат, принимается и скрывается:
    # в историю, базу и модель он не попадает.

    chat_token = find_token(user_text)

    if chat_token:

        problem = connect_github(chat_token)

        user_text = redact_secrets(user_text)

        if problem:
            st.toast(problem, icon=":material/error:")
        else:
            st.toast(
                "Токен GitHub принят.",
                icon=":material/check:"
            )

        if user_text.replace(REDACTED, "").strip() == "":
            st.rerun()

    uploaded_files = []

    for file in prompt.files:

        content = redact_secrets(
            file.getvalue().decode(
                "utf-8",
                errors="replace"
            )
        )

        uploaded_files.append({
            "name": file.name,
            "content": content
        })

    if user_text.strip() or uploaded_files:

        user_message = {
            "role": "user",
            "content": user_text,
            "files": uploaded_files
        }

        save_message(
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
        )

        st.rerun()


# ==========================================
# LABEXPERT RESPONSE
# ==========================================

if (
    st.session_state.messages
    and st.session_state.messages[-1]["role"] == "user"
):

    current_message = (
        st.session_state.messages[-1]
    )

    with st.chat_message(
        "assistant",
        avatar=":material/auto_awesome:"
    ):

        st.markdown("**LabExpert**")

        # Создаем анимированный индикатор

        progress_placeholder = st.empty()

        progress_callback = create_progress(
            progress_placeholder
        )

        try:

            response = ask_agent(
                user_message=current_message["content"],
                files=current_message.get(
                    "files",
                    []
                ),
                history=(
                    st.session_state.messages[:-1]
                ),
                progress_callback=progress_callback,
                result_callback=lambda result: save_analysis_run(
                    st.session_state.chat_id,
                    result
                ),
                github_token=st.session_state.get("gh_token")
            )

        except Exception as error:

            print(
                f"[LabExpert] Ошибка: {error}",
                flush=True
            )

            response = (
                "**Не удалось обработать запрос.**\n\n"
                "Убедитесь, что Ollama запущена "
                "и модель Qwen3:8b доступна.\n\n"
                "Подробности ошибки находятся "
                "в терминале приложения."
            )

        finally:

            # Удаляем индикатор после завершения

            progress_placeholder.empty()

    # Сохраняем ответ в PostgreSQL

    save_message(
        chat_id=st.session_state.chat_id,
        role="assistant",
        content=response
    )

    # Сохраняем ответ в истории текущей сессии

    st.session_state.messages.append({
        "role": "assistant",
        "content": response
    })

    # Пакетная проверка: следующий pull request из очереди.

    queue = st.session_state.get("pr_queue") or []

    if queue:

        submit_user_message(queue.pop(0))

    st.rerun()
