"""llm_eval — إطار تقييم ردود أي موديل بيتكلم OpenAI-compatible API."""

from .client import ChatClient, ChatError
from .runner import EvalCase, load_cases, run_cases, summarize
from .scorers import score_case

__all__ = ["ChatClient", "ChatError", "EvalCase", "load_cases", "run_cases", "summarize", "score_case"]
__version__ = "1.0.0"
