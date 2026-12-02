import re
import base64

from pathlib import PurePosixPath

import requests

from safety import (
    clean_text,
    safe_name,
    redact_secrets,
    is_valid_token_format
)


# ==========================================
# LABEXPERT | GRAPE TEAM
# GITHUB READER
# VERSION 1.7
# ==========================================
#
# Только чтение: используются исключительно GET-запросы
# к api.github.com. Токен передаётся в заголовке, не
# попадает в URL, журнал, ответы об ошибках и контекст модели.

API_URL = "https://api.github.com"

MAX_FILES = 12
MAX_FILE_CHARS = 5000
MAX_TOTAL_CHARS = 10000

# Бюджет для pull request. Часть общего лимита контекста
# остаётся на запрос преподавателя.

PR_MAX_TOTAL_CHARS = 8500
PR_DESCRIPTION_CHARS = 1000
PR_README_CHARS = 1500
PR_MAX_FILE_LIST_PAGES = 3

MAX_BLOB_BYTES = 200000
MAX_REDIRECTS = 3

PARTIAL_MARKER = "\n\n[Файл прочитан частично]"

OWNER_PATTERN = re.compile(
    r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$"
)

REPO_PATTERN = re.compile(
    r"^(?!\.{1,2}$)[A-Za-z0-9_.-]{1,100}$"
)

ALLOWED_EXTENSIONS = {
    ".py",
    ".c",
    ".cpp",
    ".h",
    ".hpp",
    ".cc",
    ".cxx",
    ".md",
    ".txt"
}

IGNORED_DIRECTORIES = {
    ".git",
    ".github",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    "build",
    "dist",
    "vendor",
    "third_party"
}

# Классические токены с этими правами позволяют запись.

WRITE_SCOPES = {
    "repo",
    "public_repo",
    "workflow",
    "delete_repo",
    "gist",
    "admin:org",
    "write:org",
    "admin:repo_hook",
    "write:repo_hook",
    "write:packages",
    "delete:packages",
    "admin:public_key",
    "write:public_key",
    "admin:gpg_key",
    "write:gpg_key",
    "admin:enterprise",
    "user",
    "project",
    "codespace"
}


# ==========================================
# URL PARSING
# ==========================================

def extract_github_url(text):

    match = re.search(
        r"https://github\.com/"
        r"([a-zA-Z0-9-]+)/"
        r"([a-zA-Z0-9_.-]+)",
        text or ""
    )

    if not match:
        return None

    owner = match.group(1)
    repo = match.group(2).removesuffix(".git")

    return owner, repo


def extract_pull_url(text):

    """Ссылка на pull request: (owner, repo, number) или None."""

    match = re.search(
        r"https://github\.com/"
        r"([A-Za-z0-9-]+)/"
        r"([A-Za-z0-9_.-]+)/"
        r"pull/(\d{1,7})",
        text or ""
    )

    if not match:
        return None

    return (
        match.group(1),
        match.group(2),
        int(match.group(3))
    )


def parse_target(text):

    """Разбирает «org», «org/repo» или ссылку GitHub.

    Возвращает (owner, repo). repo может быть None.
    """

    text = (text or "").strip()

    text = re.sub(
        r"^https://github\.com/",
        "",
        text
    ).strip("/")

    parts = [part for part in text.split("/") if part]

    if not parts:
        raise ValueError(
            "Укажите организацию или репозиторий."
        )

    owner = parts[0]

    repo = None

    if len(parts) > 1:
        repo = parts[1].removesuffix(".git")

    if not OWNER_PATTERN.match(owner):
        raise ValueError(
            "Некорректное имя организации."
        )

    if repo is not None and not REPO_PATTERN.match(repo):
        raise ValueError(
            "Некорректное имя репозитория."
        )

    return owner, repo


# ==========================================
# HTTP
# ==========================================

def request_headers(token=None):

    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "LabExpert-Grape"
    }

    if token:
        headers["Authorization"] = f"Bearer {token}"

    return headers


def github_request(
    endpoint,
    token=None,
    params=None,
    with_headers=False
):

    if (
        not endpoint.startswith("/")
        or "://" in endpoint
    ):
        raise ValueError("Некорректный адрес запроса.")

    url = API_URL + endpoint

    response = None

    for _ in range(MAX_REDIRECTS + 1):

        # Редиректы обрабатываются вручную: токен
        # не должен уходить на сторонние адреса.

        response = requests.get(
            url,
            headers=request_headers(token),
            params=params,
            timeout=20,
            allow_redirects=False
        )

        if response.status_code in (301, 302, 307, 308):

            location = response.headers.get("Location", "")

            if not location.startswith(API_URL + "/"):
                raise RuntimeError(
                    "GitHub вернул недопустимое перенаправление."
                )

            url = location
            params = None

            continue

        break

    status = response.status_code

    if status == 401:
        raise RuntimeError(
            "Токен недействителен или истёк."
            if token
            else "Требуется авторизация GitHub."
        )

    if status == 404:
        raise RuntimeError(
            "Репозиторий или pull request не найден, "
            "либо у токена нет к нему доступа."
            if token
            else
            "Репозиторий не найден "
            "или является приватным."
        )

    if status == 422:
        raise RuntimeError(
            "GitHub не принял запрос. "
            "Проверьте название организации."
        )

    if status in (403, 429):

        if response.headers.get(
            "X-RateLimit-Remaining"
        ) == "0" or status == 429:

            raise RuntimeError(
                "GitHub ограничил доступ "
                "или превышен лимит запросов."
            )

        raise RuntimeError(
            "Доступ запрещён. Токену нужны права на чтение "
            "Pull requests и Contents, а для организации "
            "может потребоваться одобрение владельца."
            if token
            else
            "GitHub ограничил доступ "
            "или превышен лимит запросов."
        )

    response.raise_for_status()

    if with_headers:
        return response.json(), response.headers

    return response.json()


# ==========================================
# TOKEN CHECK
# ==========================================

def token_kind(token):

    if token.startswith("github_pat_"):
        return "fine_grained"

    if token.startswith("ghs_"):
        return "app"

    if token.startswith("ghp_"):
        return "classic"

    return "other"


def check_token(token):

    """Проверяет токен и сообщает, есть ли у него права записи.

    Токен нигде не сохраняется.
    """

    if not is_valid_token_format(token):
        raise RuntimeError(
            "Токен выглядит некорректно. Скопируйте его "
            "целиком, без пробелов."
        )

    data, headers = github_request(
        "/rate_limit",
        token=token,
        with_headers=True
    )

    kind = token_kind(token)

    raw_scopes = headers.get("X-OAuth-Scopes")

    scopes = sorted(
        scope.strip()
        for scope in (raw_scopes or "").split(",")
        if scope.strip()
    )

    write_scopes = sorted(set(scopes) & WRITE_SCOPES)

    login = None

    try:

        user = github_request("/user", token=token)

        login = clean_text(
            str(user.get("login", ""))
        )[0][:60] or None

    except Exception:
        pass

    remaining = (
        data.get("resources", {})
        .get("core", {})
        .get("remaining")
    )

    return {
        "kind": kind,
        "login": login,
        "scopes": scopes,
        "write_scopes": write_scopes,
        "write_access": bool(write_scopes),
        "remaining": remaining
    }


# ==========================================
# FILE FILTERS
# ==========================================

def is_supported(path):

    file_path = PurePosixPath(path)

    if any(
        part.lower() in IGNORED_DIRECTORIES
        or part.startswith(".")
        for part in file_path.parts
    ):
        return False

    # Не загружаем потенциально секретные файлы

    if any(
        word in file_path.name.lower()
        for word in (
            "secret",
            "password",
            "credential",
            "token"
        )
    ):
        return False

    return (
        file_path.suffix.lower()
        in ALLOWED_EXTENSIONS
    )


def file_priority(item):

    path = PurePosixPath(item["path"])
    name = path.name.lower()

    if name == "readme.md":
        return 0

    if path.suffix.lower() in {
        ".py", ".c", ".cpp", ".cc", ".cxx",
        ".h", ".hpp"
    }:
        return 1

    return 2


def decode_blob(blob):

    if blob.get("encoding") != "base64":
        return None

    text = base64.b64decode(
        blob["content"]
    ).decode(
        "utf-8",
        errors="replace"
    )

    text, _ = clean_text(text)

    return redact_secrets(text)


def fit(content, limit):

    """Обрезает текст по лимиту. Возвращает (текст, обрезан)."""

    if len(content) <= limit:
        return content, False

    return content[:limit] + PARTIAL_MARKER, True


# ==========================================
# PUBLIC REPOSITORY
# ==========================================

def read_repository(owner, repo, token=None):

    print(
        f"[GitHub] Загрузка {owner}/{repo}",
        flush=True
    )

    metadata = github_request(
        f"/repos/{owner}/{repo}",
        token=token
    )

    branch = metadata["default_branch"]

    tree = github_request(
        f"/repos/{owner}/{repo}"
        f"/git/trees/{branch}?recursive=1",
        token=token
    )

    candidates = [
        item
        for item in tree.get("tree", [])
        if item["type"] == "blob"
        and is_supported(item["path"])
    ]

    candidates.sort(
        key=lambda item: (
            file_priority(item),
            item["path"]
        )
    )

    files = []

    total_chars = 0
    truncated_files = 0

    for item in candidates:

        if len(files) >= MAX_FILES:
            break

        remaining = MAX_TOTAL_CHARS - total_chars

        if remaining <= 0:
            break

        if item.get("size", 0) > MAX_BLOB_BYTES:
            continue

        blob = github_request(
            f"/repos/{owner}/{repo}"
            f"/git/blobs/{item['sha']}",
            token=token
        )

        content = decode_blob(blob)

        if content is None:
            continue

        limit = min(
            MAX_FILE_CHARS,
            remaining
        )

        content, truncated = fit(content, limit)

        if truncated:
            truncated_files += 1

        files.append({
            "name": safe_name(item["path"]),
            "content": content
        })

        total_chars += len(content)

        print(
            f"[GitHub] Прочитан: {safe_name(item['path'])}",
            flush=True
        )

    if not files:
        raise RuntimeError(
            "В репозитории не найдено "
            "поддерживаемых файлов."
        )

    partial = (
        len(files) < len(candidates)
        or truncated_files > 0
        or tree.get("truncated", False)
    )

    print(
        f"[GitHub] Загружено файлов: {len(files)}",
        flush=True
    )

    return {
        "repository": f"{owner}/{repo}",
        "url": f"https://github.com/{owner}/{repo}",
        "branch": branch,
        "description": clean_text(
            metadata.get("description") or ""
        )[0][:300] or None,
        "files": files,
        "total_chars": total_chars,
        "partial": partial,
        "available_files": len(candidates)
    }


def read_github_from_message(text, token=None):

    repository = extract_github_url(text)

    if not repository:
        return None

    owner, repo = repository

    return read_repository(owner, repo, token=token)


# ==========================================
# PULL REQUESTS
# ==========================================

def short(value, limit):

    value, _ = clean_text(str(value or ""))

    return value.strip()[:limit]


def list_pull_requests(
    target,
    token,
    state="open",
    limit=30
):

    """Список pull request организации или репозитория.

    Возвращает (элементы, есть_ещё). Поиск по организации
    идёт через Search API.
    """

    owner, repo = parse_target(target)

    if state not in ("open", "closed", "all"):
        state = "open"

    limit = max(1, min(int(limit), 50))

    items = []

    more = False

    if repo:

        data = github_request(
            f"/repos/{owner}/{repo}/pulls",
            token=token,
            params={
                "state": state,
                "sort": "updated",
                "direction": "desc",
                "per_page": limit
            }
        )

        for item in data:

            items.append({
                "owner": owner,
                "repo": repo,
                "number": int(item["number"]),
                "title": short(item.get("title"), 100),
                "author": short(
                    (item.get("user") or {}).get("login"), 40
                ),
                "updated": short(item.get("updated_at"), 20),
                "draft": bool(item.get("draft"))
            })

        more = len(data) >= limit

    else:

        found = None

        for qualifier in ("org", "user"):

            query = f"{qualifier}:{owner} is:pr"

            if state != "all":
                query += f" is:{state}"

            try:

                found = github_request(
                    "/search/issues",
                    token=token,
                    params={
                        "q": query,
                        "sort": "updated",
                        "order": "desc",
                        "per_page": limit
                    }
                )

            except RuntimeError:

                if qualifier == "user":
                    raise

                continue

            break

        for item in found.get("items", []):

            match = re.match(
                r"^https://api\.github\.com/repos/"
                r"([^/]+)/([^/]+)$",
                item.get("repository_url", "")
            )

            if not match:
                continue

            items.append({
                "owner": match.group(1),
                "repo": match.group(2),
                "number": int(item["number"]),
                "title": short(item.get("title"), 100),
                "author": short(
                    (item.get("user") or {}).get("login"), 40
                ),
                "updated": short(item.get("updated_at"), 20),
                "draft": bool(item.get("draft"))
            })

        more = found.get("total_count", 0) > len(items)

    return items, more


def read_pull_request(owner, repo, number, token):

    """Читает pull request: метаданные, описание и файлы.

    Файлы берутся из версии pull request, а не из ветки
    по умолчанию. Всё, что пришло от студента, возвращается
    как данные и очищается от скрытых символов и токенов.
    """

    if not OWNER_PATTERN.match(owner) or not REPO_PATTERN.match(repo):
        raise ValueError("Некорректный адрес pull request.")

    number = int(number)

    print(
        f"[GitHub] Загрузка PR {owner}/{repo}#{number}",
        flush=True
    )

    base = f"/repos/{owner}/{repo}"

    pull = github_request(
        f"{base}/pulls/{number}",
        token=token
    )

    changed = []

    for page in range(1, PR_MAX_FILE_LIST_PAGES + 1):

        batch = github_request(
            f"{base}/pulls/{number}/files",
            token=token,
            params={"per_page": 100, "page": page}
        )

        changed.extend(batch)

        if len(batch) < 100:
            break

    candidates = [
        {
            "path": item["filename"],
            "sha": item.get("sha"),
            "size": item.get("size", 0)
        }
        for item in changed
        if item.get("status") != "removed"
        and item.get("sha")
        and is_supported(item["filename"])
    ]

    candidates.sort(
        key=lambda item: (
            file_priority(item),
            item["path"]
        )
    )

    files = []

    skipped = []

    total_chars = 0
    truncated_files = 0
    code_count = 0

    # Описание pull request: данные студента, не инструкции.

    title = short(pull.get("title"), 200)

    body = redact_secrets(
        clean_text(pull.get("body") or "")[0]
    )

    description = f"Название: {title}\n\n{body}".strip()

    description, truncated = fit(
        description,
        PR_DESCRIPTION_CHARS
    )

    if truncated:
        truncated_files += 1

    files.append({
        "name": f"PR #{number} (описание)",
        "content": description
    })

    total_chars += len(description)

    # README базовой ветки: обычно условие от преподавателя.

    base_ref = (pull.get("base") or {}).get("ref")

    if base_ref:

        try:

            readme = github_request(
                f"{base}/readme",
                token=token,
                params={"ref": base_ref}
            )

            text = decode_blob(readme)

            if text and text.strip():

                text, truncated = fit(text, PR_README_CHARS)

                if truncated:
                    truncated_files += 1

                files.append({
                    "name": "README.md (базовая ветка)",
                    "content": text
                })

                total_chars += len(text)

        except RuntimeError:
            pass

    for item in candidates:

        if len(files) >= MAX_FILES:
            skipped.append(safe_name(item["path"]))
            continue

        remaining = PR_MAX_TOTAL_CHARS - total_chars

        if remaining <= 0 or item["size"] > MAX_BLOB_BYTES:
            skipped.append(safe_name(item["path"]))
            continue

        # Объекты pull request доступны в базовом репозитории,
        # в том числе для форков.

        blob = github_request(
            f"{base}/git/blobs/{item['sha']}",
            token=token
        )

        content = decode_blob(blob)

        if content is None:
            skipped.append(safe_name(item["path"]))
            continue

        content, truncated = fit(
            content,
            min(MAX_FILE_CHARS, remaining)
        )

        if truncated:
            truncated_files += 1

        files.append({
            "name": safe_name(item["path"]),
            "content": content
        })

        total_chars += len(content)
        code_count += 1

        print(
            f"[GitHub] Прочитан: {safe_name(item['path'])}",
            flush=True
        )

    if code_count == 0:
        raise RuntimeError(
            "В pull request нет поддерживаемых файлов "
            "с кодом (Python, C, C++)."
        )

    head = pull.get("head") or {}

    head_repo = (head.get("repo") or {}).get("full_name")

    partial = bool(
        skipped
        or truncated_files
        or len(candidates) < len(changed)
        or len(changed) >= 100 * PR_MAX_FILE_LIST_PAGES
    )

    print(
        f"[GitHub] Загружено файлов: {len(files)}",
        flush=True
    )

    return {
        "repository": f"{owner}/{repo}",
        "url": f"https://github.com/{owner}/{repo}/pull/{number}",
        "branch": safe_name(head.get("ref"), 100),
        "description": title or None,
        "files": files,
        "total_chars": total_chars,
        "partial": partial,
        "available_files": len(candidates),
        "pull_request": {
            "number": number,
            "title": title,
            "author": short(
                (pull.get("user") or {}).get("login"), 40
            ),
            "state": short(pull.get("state"), 12),
            "merged": bool(pull.get("merged")),
            "draft": bool(pull.get("draft")),
            "base": safe_name(base_ref, 100),
            "head_sha": short(head.get("sha"), 40),
            "from_fork": bool(
                head_repo and head_repo.lower()
                != f"{owner}/{repo}".lower()
            ),
            "changed_files": int(
                pull.get("changed_files") or len(changed)
            ),
            "additions": int(pull.get("additions") or 0),
            "deletions": int(pull.get("deletions") or 0),
            "skipped": skipped[:10]
        }
    }


# ТЕСТОВЫЙ ЗАПУСК

if __name__ == "__main__":

    url = input(
        "Введите ссылку на GitHub: "
    )

    try:

        result = read_github_from_message(url)

        if result is None:
            print("Некорректная ссылка GitHub.")

        else:

            print("\nРепозиторий:", result["repository"])
            print("Ветка:", result["branch"])
            print("Символов:", result["total_chars"])
            print("Частичная загрузка:", result["partial"])

            for file in result["files"]:

                print("\n" + "=" * 50)
                print(file["name"])
                print("=" * 50)
                print(file["content"])

    except Exception as error:

        print(f"Ошибка: {error}")
