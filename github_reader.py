import re
import base64

from pathlib import PurePosixPath

import requests


# LABEXPERT | GRAPE TEAM
# GITHUB REPOSITORY READER

API_URL = "https://api.github.com"

MAX_FILES = 12
MAX_FILE_CHARS = 5000
MAX_TOTAL_CHARS = 10000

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


def github_request(endpoint):

    response = requests.get(
        API_URL + endpoint,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "LabExpert-Grape"
        },
        timeout=20
    )

    if response.status_code == 404:
        raise RuntimeError(
            "Репозиторий не найден "
            "или является приватным."
        )

    if response.status_code in (403, 429):
        raise RuntimeError(
            "GitHub ограничил доступ "
            "или превышен лимит запросов."
        )

    response.raise_for_status()

    return response.json()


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


def read_repository(owner, repo):

    print(
        f"[GitHub] Загрузка {owner}/{repo}",
        flush=True
    )

    metadata = github_request(
        f"/repos/{owner}/{repo}"
    )

    branch = metadata["default_branch"]

    tree = github_request(
        f"/repos/{owner}/{repo}"
        f"/git/trees/{branch}?recursive=1"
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

        if item.get("size", 0) > 200000:
            continue

        blob = github_request(
            f"/repos/{owner}/{repo}"
            f"/git/blobs/{item['sha']}"
        )

        if blob.get("encoding") != "base64":
            continue

        content = base64.b64decode(
            blob["content"]
        ).decode(
            "utf-8",
            errors="replace"
        )

        limit = min(
            MAX_FILE_CHARS,
            remaining
        )

        if len(content) > limit:

            content = content[:limit]
            truncated_files += 1

            content += (
                "\n\n[Файл прочитан частично]"
            )

        files.append({
            "name": item["path"],
            "content": content
        })

        total_chars += len(content)

        print(
            f"[GitHub] Прочитан: {item['path']}",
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
        "description": metadata.get("description"),
        "files": files,
        "total_chars": total_chars,
        "partial": partial,
        "available_files": len(candidates)
    }


def read_github_from_message(text):

    repository = extract_github_url(text)

    if not repository:
        return None

    owner, repo = repository

    return read_repository(owner, repo)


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
