import re
from typing import List

import logging

from utils.voice import sanitize_text

logger = logging.getLogger(__name__)


def _basic_sentence_split(text: str) -> List[str]:
    """Split prose without requiring a heavyweight language model."""

    sentences = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [sentence.strip() for sentence in sentences if sanitize_text(sentence.strip())]


def posttextparser(obj, *, tried: bool = False) -> List[str]:
    """Split story text, using spaCy when installed and a safe fallback otherwise."""

    text: str = re.sub(r"\s+", " ", obj).strip()
    try:
        import spacy

        nlp = spacy.load("en_core_web_sm")
    except (ImportError, OSError):
        logger.info("spaCy sentence model unavailable; using built-in story splitter")
        return _basic_sentence_split(text)

    doc = nlp(text)
    return [line.text for line in doc.sents if sanitize_text(line.text)]
