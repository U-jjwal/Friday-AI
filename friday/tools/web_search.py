"""
web_search.py — Live web search using ddgs and trafilatura.
"""

from __future__ import annotations

import json
import logging

from ddgs import DDGS
import trafilatura

from friday.utils.logger import log_tool_call

logger = logging.getLogger("friday")


def web_search(query: str) -> str:
    """
    Searches the web AND reads the content to answer the user's question directly. Use for any informational question.
    Perform a live web search using DuckDuckGo, fetch the top pages, and extract their main content.
    Use this for queries about current events, news, or anything not in training data.

    Parameters
    ----------
    query : str
        The search query.

    Returns
    -------
    str
        A JSON-formatted list of objects containing 'url', 'title', and 'extracted_text' for successfully fetched pages.
    """
    logger.info(f"Performing web search for: '{query}'")
    try:
        ddgs = DDGS()
        # Stage 1: Get top 5 URLs
        results = list(ddgs.text(query, max_results=5))
        
        if not results:
            result_str = "No results found."
            log_tool_call("web_search", query, result_str, success=False)
            return result_str

        # Stage 2: Fetch and extract
        extracted_pages = []
        for res in results:
            url = res.get("href", "")
            title = res.get("title", "")
            if not url:
                continue
                
            logger.debug(f"Fetching URL: {url}")
            # fetch_url has a built-in timeout and handles SSL/HTTP errors gracefully
            downloaded = trafilatura.fetch_url(url)
            if not downloaded:
                logger.debug(f"Failed to fetch or timed out: {url}")
                continue
                
            text = trafilatura.extract(downloaded)
            if not text or len(text.strip()) < 50:
                logger.debug(f"Extraction failed or too short for: {url}")
                continue
                
            # Cap at ~1500 chars to avoid blowing up context window
            capped_text = text[:1500] + ("..." if len(text) > 1500 else "")
            
            extracted_pages.append({
                "url": url,
                "title": title,
                "extracted_text": capped_text
            })

        if not extracted_pages:
            result_str = "Found search results but could not extract content from any of the pages."
            log_tool_call("web_search", query, result_str, success=False)
            return result_str

        result_str = json.dumps(extracted_pages, indent=2, ensure_ascii=False)
        log_tool_call("web_search", query, f"Extracted {len(extracted_pages)} pages.", success=True)
        return result_str
        
    except Exception as e:
        error_msg = f"Web search failed: {e}"
        logger.error(error_msg)
        log_tool_call("web_search", query, error_msg, success=False)
        return error_msg
