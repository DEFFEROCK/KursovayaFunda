import asyncio
import json
import traceback

from time import perf_counter

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


# ==========================================
# LABEXPERT | GRAPE TEAM
# EXTERNAL MCP CLIENT
# VERSION 1.4
# ==========================================

MCP_SERVERS = {
    "microsoft-learn": "https://learn.microsoft.com/api/mcp",
    "deepwiki": "https://mcp.deepwiki.com/mcp"
}

MCP_TIMEOUT = 30


# ==========================================
# SDK COMPATIBILITY
# ==========================================

def get_field(obj, new_name, old_name, default=None):

    if hasattr(obj, new_name):
        return getattr(obj, new_name)

    return getattr(obj, old_name, default)


# ==========================================
# GET AVAILABLE TOOLS
# ==========================================

async def list_mcp_tools(server_name):

    if server_name not in MCP_SERVERS:
        raise ValueError(
            f"Неизвестный MCP-сервер: {server_name}"
        )

    url = MCP_SERVERS[server_name]

    async with streamable_http_client(url) as streams:

        read_stream = streams[0]
        write_stream = streams[1]

        async with ClientSession(
            read_stream,
            write_stream
        ) as session:

            await session.initialize()

            result = await session.list_tools()

            tools = []

            for tool in result.tools:

                tools.append({
                    "name": tool.name,
                    "description": tool.description,
                    "schema": get_field(
                        tool,
                        "input_schema",
                        "inputSchema",
                        {}
                    )
                })

            return tools


# ==========================================
# CALL EXTERNAL MCP TOOL
# ==========================================

async def call_mcp_tool(
    server_name,
    tool_name,
    arguments
):

    if server_name not in MCP_SERVERS:
        raise ValueError(
            f"Неизвестный MCP-сервер: {server_name}"
        )

    url = MCP_SERVERS[server_name]

    started = perf_counter()

    print(
        f"[MCP] Сервер: {server_name}",
        flush=True
    )

    print(
        f"[MCP] Инструмент: {tool_name}",
        flush=True
    )

    print(
        f"[MCP] Аргументы: {arguments}",
        flush=True
    )

    async with streamable_http_client(url) as streams:

        read_stream = streams[0]
        write_stream = streams[1]

        async with ClientSession(
            read_stream,
            write_stream
        ) as session:

            await session.initialize()

            result = await session.call_tool(
                tool_name,
                arguments=arguments
            )

            is_error = get_field(
                result,
                "is_error",
                "isError",
                False
            )

            if is_error:
                raise RuntimeError(
                    str(result.content)
                )

            parts = []

            for item in result.content:

                if item.type == "text":
                    parts.append(item.text)

            answer = "\n\n".join(parts)

            structured_content = get_field(
                result,
                "structured_content",
                "structuredContent"
            )

            if not answer and structured_content is not None:

                answer = json.dumps(
                    structured_content,
                    ensure_ascii=False,
                    indent=2
                )

            if not answer.strip():

                raise RuntimeError(
                    "MCP не вернул текстовый результат."
                )

    elapsed = round(
        perf_counter() - started,
        2
    )

    print(
        f"[MCP] Вызов завершен за {elapsed} сек.",
        flush=True
    )

    return answer


# ==========================================
# SYNCHRONOUS WRAPPER
# ==========================================

def run_mcp_tool(
    server_name,
    tool_name,
    arguments
):

    async def execute():

        return await asyncio.wait_for(
            call_mcp_tool(
                server_name,
                tool_name,
                arguments
            ),
            timeout=MCP_TIMEOUT
        )

    return asyncio.run(execute())


# ==========================================
# MCP TEST
# ==========================================

async def main():

    print("=" * 55)
    print("LABEXPERT — EXTERNAL MCP TEST")
    print("GRAPE TEAM")
    print("=" * 55)

    print("\n1 — Microsoft Learn")
    print("2 — DeepWiki")

    choice = input(
        "\nВыберите MCP-сервер: "
    ).strip()

    servers = {
        "1": "microsoft-learn",
        "2": "deepwiki"
    }

    server = servers.get(choice)

    if not server:

        print("Неизвестный сервер.")
        return

    print(
        f"\n[MCP] Подключение к {server}..."
    )

    tools = await asyncio.wait_for(
        list_mcp_tools(server),
        timeout=MCP_TIMEOUT
    )

    if not tools:

        print("Инструменты не найдены.")
        return

    print(
        f"\n[MCP] Подключение успешно."
    )

    print(
        f"[MCP] Найдено инструментов: {len(tools)}"
    )

    for index, tool in enumerate(tools, 1):

        print(f"\n{index}. {tool['name']}")

        print(
            tool["description"] or ""
        )

    choice = input(
        "\nНомер инструмента: "
    ).strip()

    if not choice.isdigit():

        print("Введите номер инструмента.")
        return

    index = int(choice) - 1

    if not 0 <= index < len(tools):

        print("Неверный номер.")
        return

    selected = tools[index]

    print(
        f"\nВыбран инструмент: {selected['name']}"
    )

    print("\nСхема аргументов:")

    print(
        json.dumps(
            selected["schema"],
            ensure_ascii=False,
            indent=2
        )
    )

    raw_arguments = input(
        "\nВведите аргументы в формате JSON: "
    )

    try:

        arguments = json.loads(
            raw_arguments or "{}"
        )

    except json.JSONDecodeError:

        print("Ошибка: некорректный JSON.")
        return

    if not isinstance(arguments, dict):

        print(
            "Аргументы должны быть JSON-объектом."
        )

        return

    result = await asyncio.wait_for(
        call_mcp_tool(
            server,
            selected["name"],
            arguments
        ),
        timeout=MCP_TIMEOUT
    )

    print("\n" + "=" * 55)
    print("MCP RESULT")
    print("=" * 55)

    print(result)

    print("\n[MCP] SUCCESS")


# ==========================================
# ENTRY POINT
# ==========================================

if __name__ == "__main__":

    try:

        asyncio.run(main())

    except KeyboardInterrupt:

        print("\n[MCP] Работа остановлена.")

    except Exception:

        print("\n[MCP] ERROR:")

        traceback.print_exc()

        raise SystemExit(1)
