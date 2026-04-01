"""
Web Search Skill — supports Tavily, Brave, Serper, and DuckDuckGo.
Returns structured results ready to pass into any agent framework.
"""
import os
from dataclasses import dataclass
from typing import Optional


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str
    score: float = 0.0


def search_tavily(query: str, max_results: int = 5, search_depth: str = "basic") -> list[SearchResult]:
    """Best for: AI/research queries, returns clean summaries."""
    from tavily import TavilyClient
    client = TavilyClient(api_key=os.environ["TAVILY_API_KEY"])
    response = client.search(query=query, max_results=max_results, search_depth=search_depth)
    return [
        SearchResult(title=r["title"], url=r["url"], snippet=r["content"], score=r.get("score", 0))
        for r in response.get("results", [])
    ]


def search_brave(query: str, max_results: int = 5) -> list[SearchResult]:
    """Best for: general web search, privacy-focused."""
    import httpx
    response = httpx.get(
        "https://api.search.brave.com/res/v1/web/search",
        params={"q": query, "count": max_results},
        headers={"Accept": "application/json", "X-Subscription-Token": os.environ["BRAVE_SEARCH_API_KEY"]},
    )
    response.raise_for_status()
    results = response.json().get("web", {}).get("results", [])
    return [
        SearchResult(title=r["title"], url=r["url"], snippet=r.get("description", ""))
        for r in results
    ]


def search_serper(query: str, max_results: int = 5) -> list[SearchResult]:
    """Best for: SEO / marketing queries, includes featured snippets."""
    import httpx
    response = httpx.post(
        "https://google.serper.dev/search",
        json={"q": query, "num": max_results},
        headers={"X-API-KEY": os.environ["SERPER_API_KEY"], "Content-Type": "application/json"},
    )
    response.raise_for_status()
    results = response.json().get("organic", [])
    return [
        SearchResult(title=r["title"], url=r["link"], snippet=r.get("snippet", ""))
        for r in results
    ]


def search(query: str, provider: str = "tavily", max_results: int = 5) -> str:
    """
    Unified search interface — returns formatted string for direct agent use.
    provider: 'tavily' | 'brave' | 'serper'
    """
    providers = {"tavily": search_tavily, "brave": search_brave, "serper": search_serper}
    func = providers.get(provider, search_tavily)
    results = func(query, max_results)
    return "\n\n".join(
        f"**{r.title}**\n{r.url}\n{r.snippet}" for r in results
    )
