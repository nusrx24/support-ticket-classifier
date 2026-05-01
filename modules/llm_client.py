"""
modules/llm_client.py
Factory that returns the correct LangChain LLM based on config.
"""
from __future__ import annotations

import logging
from functools import lru_cache

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_llm_client(temperature: float = 0.0):
    """
    Returns a LangChain chat model, choosing provider from config.
    Result is cached so the client is only instantiated once.
    """
    from config import LLM_PROVIDER, OPENAI_MODEL, OPENAI_API_KEY, GEMINI_MODEL, GOOGLE_API_KEY

    if LLM_PROVIDER == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI
        logger.info("LLM client: Google Gemini — %s", GEMINI_MODEL)
        return ChatGoogleGenerativeAI(
            model=GEMINI_MODEL,
            temperature=temperature,
            google_api_key=GOOGLE_API_KEY,
        )

    # Default: OpenAI
    from langchain_openai import ChatOpenAI
    logger.info("LLM client: OpenAI — %s", OPENAI_MODEL)
    return ChatOpenAI(
        model=OPENAI_MODEL,
        temperature=temperature,
        api_key=OPENAI_API_KEY,
    )
