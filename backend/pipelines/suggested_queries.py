import logging
import json
import re
import ast
from typing import List
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage
from backend.core.config import settings

logger = logging.getLogger(__name__)

FALLBACK_STARTERS = [
    "What is the primary methodology or architecture presented?",
    "What are the main findings or empirical evaluation results?",
    "What are the key conclusions or limitations discussed?",
]

def _parse_questions_from_response(raw_text: str) -> List[str]:
    cleaned = raw_text.strip()
    if "```" in cleaned:
        cleaned = re.sub(r"```(?:json)?", "", cleaned).strip()

    # 1. Direct JSON parse
    try:
        data = json.loads(cleaned)
        if isinstance(data, list):
            res = [str(x).strip() for x in data if str(x).strip()]
            if len(res) >= 2:
                return res[:3]
        if isinstance(data, dict):
            for v in data.values():
                if isinstance(v, list):
                    res = [str(x).strip() for x in v if str(x).strip()]
                    if len(res) >= 2:
                        return res[:3]
    except Exception:
        pass

    # 2. Match array bracket [...]
    match = re.search(r"\[[\s\S]*\]", cleaned)
    if match:
        arr_str = match.group(0)
        try:
            data = json.loads(arr_str)
            if isinstance(data, list):
                res = [str(x).strip() for x in data if str(x).strip()]
                if len(res) >= 2:
                    return res[:3]
        except Exception:
            try:
                data = ast.literal_eval(arr_str)
                if isinstance(data, list):
                    res = [str(x).strip() for x in data if str(x).strip()]
                    if len(res) >= 2:
                        return res[:3]
            except Exception:
                pass

    # 3. Fallback: Parse question lines ending with ?
    lines = [l.strip() for l in cleaned.splitlines() if l.strip()]
    questions = []
    for l in lines:
        cleaned_line = re.sub(r"^[\d\.\-\*\s\"'\[\]]+", "", l).rstrip("\"',")
        if "?" in cleaned_line and len(cleaned_line) > 10:
            questions.append(cleaned_line)
    if len(questions) >= 2:
        return questions[:3]

    return []

def generate_suggested_queries(text_sample: str, filename: str = "") -> List[str]:
    """
    Generates 3 document-specific suggested starter questions using a single cheap LLM call.
    Runs once per document ingestion and is cached in the database.
    """
    if not text_sample or not text_sample.strip():
        return FALLBACK_STARTERS

    try:
        llm = ChatGoogleGenerativeAI(
            model="gemini-3.1-flash-lite",
            google_api_key=settings.GEMINI_API_KEY,
            temperature=0.2
        )

        system_prompt = (
            "You are an expert research analyst. Based on the provided document excerpt, "
            "generate exactly 3 insightful, concise, and highly document-specific questions "
            "that a researcher or professional reading this document would ask.\n"
            "Format requirements:\n"
            "- Return strictly a JSON array containing 3 strings.\n"
            "- Example: [\"What is the primary revenue driver reported for Q2?\", \"How did the cloud segment grow year-over-year?\", \"What was the operating margin?\"]"
        )

        prompt = f"Document Filename: {filename}\n\nDocument Excerpt:\n{text_sample[:3000]}"

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=prompt)
        ]

        response_content = llm.invoke(messages).content
        if isinstance(response_content, list):
            text_parts = []
            for part in response_content:
                if isinstance(part, str):
                    text_parts.append(part)
                elif isinstance(part, dict) and "text" in part:
                    text_parts.append(part["text"])
            raw_text = " ".join(text_parts).strip()
        else:
            raw_text = str(response_content).strip()

        questions = _parse_questions_from_response(raw_text)
        if questions and len(questions) >= 2:
            return questions[:3]

        return FALLBACK_STARTERS


    except Exception as e:
        print(f"DEBUG: Exception in generate_suggested_queries: {e}", flush=True)
        logger.warning(f"Failed to generate suggested queries for {filename}: {e}", exc_info=True)
        return FALLBACK_STARTERS


