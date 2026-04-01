"""
Browser Automation Skill — Playwright-based.

Use cases: web scraping, form filling, UI testing, screenshot capture.
For production agents needing browser-use, consider browserbase.com for cloud browsers.
"""
import os
import asyncio
from dataclasses import dataclass


@dataclass
class PageContent:
    url: str
    title: str
    text: str
    html: str


async def scrape_page(url: str, wait_for: str = "networkidle") -> PageContent:
    """Scrape a single page and return cleaned text content."""
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.goto(url, wait_until=wait_for)
        title = await page.title()
        text = await page.inner_text("body")
        html = await page.content()
        await browser.close()
    return PageContent(url=url, title=title, text=text.strip(), html=html)


async def take_screenshot(url: str, output_path: str = "/tmp/screenshot.png") -> str:
    """Take a full-page screenshot and return the file path."""
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={"width": 1280, "height": 900})
        await page.goto(url)
        await page.screenshot(path=output_path, full_page=True)
        await browser.close()
    return output_path


async def fill_and_submit_form(url: str, form_data: dict[str, str], submit_selector: str) -> str:
    """Fill a web form and click submit. Returns page text after submission."""
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.goto(url)
        for selector, value in form_data.items():
            await page.fill(selector, value)
        await page.click(submit_selector)
        await page.wait_for_load_state("networkidle")
        result = await page.inner_text("body")
        await browser.close()
    return result


def scrape(url: str) -> str:
    """Sync wrapper — returns page text for direct agent use."""
    result = asyncio.run(scrape_page(url))
    return f"# {result.title}\n\n{result.text[:5000]}"  # cap at 5k chars


# ── Firecrawl (managed, cleaner output) ──────────────────────────────────────
def firecrawl_scrape(url: str) -> str:
    """
    Use Firecrawl for cleaner markdown output — strips nav/ads/boilerplate.
    Best for feeding to LLMs.
    """
    from firecrawl import FirecrawlApp
    app = FirecrawlApp(api_key=os.environ["FIRECRAWL_API_KEY"])
    result = app.scrape_url(url, formats=["markdown"])
    return result.get("markdown", "")


def firecrawl_crawl(base_url: str, max_pages: int = 10) -> list[dict]:
    """Crawl an entire site and return pages as markdown."""
    from firecrawl import FirecrawlApp
    app = FirecrawlApp(api_key=os.environ["FIRECRAWL_API_KEY"])
    result = app.crawl_url(base_url, limit=max_pages, formats=["markdown"])
    return result.get("data", [])
