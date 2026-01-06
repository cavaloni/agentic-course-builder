from src.tools.mocks import get_fetch_tool, get_llm_tool, get_search_tool


def get_search():
    return get_search_tool()


def get_fetch():
    return get_fetch_tool()


def get_llm():
    return get_llm_tool()
