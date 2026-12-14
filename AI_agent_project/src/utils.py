"""Shared utilities: logging, retry with exponential backoff, and LLM factory."""

from __future__ import annotations

import functools
import logging
import os
import time
from typing import Any, Callable, Optional, Tuple, Type, TypeVar

T = TypeVar("T")


def get_logger(name: str = "ecommerce_agent") -> logging.Logger:
    """Return a configured console logger."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "[%(asctime)s] %(levelname)s %(name)s: %(message)s",
            datefmt="%H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger


def retry_with_backoff(
    max_retries: int = 3,
    base_delay: float = 1.0,
    exceptions: Tuple[Type[BaseException], ...] = (Exception,),
) -> Callable[[Callable[..., T]], Callable[..., T]]:
    """Decorator that retries a function on failure using exponential backoff."""

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> T:
            logger = get_logger()
            last_exc: Optional[BaseException] = None
            for attempt in range(1, max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as exc:
                    last_exc = exc
                    if attempt == max_retries:
                        break
                    delay = base_delay * (2 ** (attempt - 1))
                    logger.warning(
                        "%s failed (attempt %d/%d): %s. Retrying in %.1fs...",
                        func.__name__,
                        attempt,
                        max_retries,
                        exc,
                        delay,
                    )
                    time.sleep(delay)
            assert last_exc is not None
            raise last_exc

        return wrapper

    return decorator


def get_chat_model(provider: str = "auto", model_name: Optional[str] = None) -> Tuple[Optional[Any], str]:
    """
    Initialize a LangChain chat model based on available credentials/services.
    Returns (llm_instance_or_None, resolved_provider_label).
    """
    logger = get_logger()

    if provider in ("auto", "openai") and os.getenv("OPENAI_API_KEY"):
        try:
            from langchain_openai import ChatOpenAI  # type: ignore

            chosen = model_name or "gpt-4o-mini"
            return ChatOpenAI(model=chosen, temperature=0.2, timeout=45), f"openai:{chosen}"
        except Exception as exc:
            logger.warning("OpenAI init failed (%s), falling back...", exc)

    if provider in ("auto", "ollama"):
        try:
            import requests
            from langchain_ollama import ChatOllama

            host = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
            resp = requests.get(f"{host}/api/tags", timeout=3)
            if resp.status_code == 200:
                models = [m.get("name", "") for m in resp.json().get("models", [])]
                chosen = model_name or (models[0] if models else "llama3.2:3b")
                return (
                    ChatOllama(model=chosen, temperature=0.1, num_predict=350),
                    f"ollama:{chosen}",
                )
        except Exception as exc:
            logger.warning("Ollama unavailable (%s); deterministic fallback will be used.", exc)

    return None, "deterministic_fallback"
