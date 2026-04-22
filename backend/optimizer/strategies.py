"""Four compression strategies for Spaceman Speech.

All strategies preserve prompt engineering structure:
- Role/persona definitions
- Negations and constraints
- Output format specs
- Examples / few-shot blocks
- Chain-of-thought triggers
- Numbers, names, technical terms
"""

from __future__ import annotations

import re
from typing import Optional

# ---------------------------------------------------------------------------
# Shared constants
# ---------------------------------------------------------------------------

POLITENESS_PATTERNS = [
    r"\bplease\b",
    r"\bcould you\b",
    r"\bwould you\b",
    r"\bcan you\b",
    r"\bi need you to\b",
    r"\bi want you to\b",
    r"\bi would like you to\b",
    r"\bi would like\b",
    r"\bi'd like you to\b",
    r"\bi'd appreciate if you\b",
    r"\bkindly\b",
    r"\bif possible\b",
    r"\bif you don't mind\b",
    r"\bif you could\b",
    r"\bthank you\b",
    r"\bthanks\b",
    r"\bthank you in advance\b",
]

FILLER_WORDS = {
    "actually", "basically", "literally", "essentially", "really", "very",
    "quite", "rather", "somewhat", "simply", "definitely", "certainly",
    "obviously", "clearly", "honestly", "frankly", "apparently",
    "practically", "virtually", "absolutely", "totally", "completely",
    "entirely", "utterly", "perfectly",
}

HEDGE_PHRASES = [
    r"\bi think\b",
    r"\bit seems like\b",
    r"\bit appears that\b",
    r"\bsort of\b",
    r"\bkind of\b",
    r"\bmore or less\b",
    r"\bto some extent\b",
    r"\bin my opinion\b",
]

PHRASE_COMPRESSIONS = {
    "in order to": "to",
    "due to the fact that": "because",
    "a large number of": "many",
    "at this point in time": "now",
    "in the event that": "if",
    "for the purpose of": "to",
    "with regard to": "about",
    "with respect to": "about",
    "on the other hand": "alternatively",
    "as a result of": "from",
    "in addition to": "also",
    "take into consideration": "consider",
    "make sure that": "ensure",
    "in such a way that": "so",
    "a number of": "several",
    "the majority of": "most",
    "in the near future": "soon",
    "at the present time": "now",
    "is able to": "can",
    "has the ability to": "can",
    "in spite of the fact that": "although",
    "regardless of the fact that": "although",
    "the reason is because": "because",
    "prior to": "before",
    "subsequent to": "after",
    "in the process of": "",
    "it is important to note that": "",
    "it should be noted that": "",
    "as a matter of fact": "",
    "needless to say": "",
    "it goes without saying": "",
}

WORD_COMPRESSIONS = {
    "analyze": "check",
    "analysis": "check",
    "identify": "find",
    "determine": "find",
    "provide": "give",
    "generate": "make",
    "construct": "build",
    "summarize": "sum",
    "summary": "sum",
    "explanation": "explain",
    "differences": "diff",
    "difference": "diff",
    "month over month": "MoM",
    "year over year": "YoY",
    "highest": "top",
    "lowest": "bottom",
    "maximum": "max",
    "minimum": "min",
    "additional": "more",
    "approximately": "~",
    "information": "info",
    "configuration": "config",
    "documentation": "docs",
    "application": "app",
    "demonstrate": "show",
    "demonstrate": "show",
    "implement": "build",
    "implementation": "build",
    "functionality": "feature",
    "utilize": "use",
    "utilization": "use",
    "modification": "change",
    "modify": "change",
    "requirement": "need",
    "requirements": "needs",
    "assistance": "help",
    "assist": "help",
    "accomplish": "do",
    "accomplish": "do",
    "investigate": "check",
    "investigation": "check",
    "performance": "perf",
    "optimization": "optimize",
    "description": "desc",
    "repository": "repo",
    "environment": "env",
    "development": "dev",
    "production": "prod",
}

# Words that must NEVER be removed (prompt engineering signals)
PROTECTED_PATTERNS = {
    # Negations
    "not", "no", "never", "don't", "doesn't", "didn't", "won't", "can't",
    "shouldn't", "wouldn't", "couldn't", "without", "nor", "neither",
    # Chain-of-thought triggers
    "step", "steps", "think", "reason", "reasoning", "explain", "why",
    "because", "therefore", "however",
    # Output format
    "json", "csv", "xml", "html", "markdown", "table", "list", "bullet",
    "format", "return", "output", "respond",
    # Technical terms preserved
    "api", "sql", "url", "http", "code", "function", "class", "variable",
    "error", "bug", "fix", "test", "deploy", "docker", "git",
}

# Stopwords to remove in aggressive modes (but NOT protected words)
STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "do", "does", "did", "to", "of", "for", "with", "and", "or", "that",
    "this", "these", "those", "it", "as", "at", "by", "from", "into", "on",
    "in", "about", "than", "then", "very", "really", "just", "some", "any",
    "my", "your", "our", "their", "me", "you", "we", "they", "he", "she",
    "him", "her", "them", "there", "here", "have", "has", "had", "will",
    "would", "should", "could", "may", "might", "must", "shall", "am",
    "so", "but", "if", "while", "when", "where", "which", "who", "what",
    "how", "also", "each", "every", "both", "few", "more", "most", "other",
    "such", "only", "own", "same", "too", "s", "t", "d", "ll", "ve", "re",
}


# ---------------------------------------------------------------------------
# Helper: detect prompt engineering sections in original text
# ---------------------------------------------------------------------------

def _detect_role(text: str) -> Optional[str]:
    """Extract role/persona if present."""
    patterns = [
        r"(?:you are|act as|behave as|role:?\s*)\s*(?:a |an )?(.+?)(?:\.|,|$)",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            return m.group(1).strip().rstrip(".")
    return None


def _detect_output_format(text: str) -> Optional[str]:
    """Extract desired output format if specified."""
    patterns = [
        r"(?:(?:present|return|output|format|respond|give)\s+(?:the\s+)?(?:results?\s+)?(?:as|in|with)\s+(?:a\s+)?)(.+?)(?:\.|,|$)",
        r"(?:in\s+(?:a\s+)?)((?:json|csv|markdown|table|bullet|list|xml|html)\s*\w*)",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            return m.group(1).strip().rstrip(".")
    return None


def _detect_examples(text: str) -> Optional[str]:
    """Extract examples/few-shot blocks if present.
    Only matches explicit example blocks, not casual mentions of 'example'."""
    patterns = [
        # Matches "Example:" or "Examples:" followed by content until double newline
        r"(?:examples?|e\.g\.)\s*:\s*(.+?)(?:\n\n|$)",
        # Matches explicit input/output pairs
        r"(input:\s*.+?\s*output:\s*.+?)(?:\n\n|$)",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE | re.DOTALL)
        if m:
            return m.group(0).strip()
    return None


def _detect_constraints(text: str) -> list[str]:
    """Extract constraints/negations/limits."""
    constraints = []
    # Negation sentences
    for sent in re.split(r'[.!?]+', text):
        sent = sent.strip()
        if not sent:
            continue
        lower = sent.lower()
        if any(neg in lower for neg in ["don't", "do not", "never", "must not",
                                         "should not", "shouldn't", "without",
                                         "avoid", "exclude", "only", "limit",
                                         "maximum", "minimum", "at most", "at least",
                                         "no more than", "no less than"]):
            constraints.append(sent.strip())
    return constraints


# ---------------------------------------------------------------------------
# Strategy 1: MILD
# ---------------------------------------------------------------------------

def mild(text: str, nlp=None) -> str:
    """Remove politeness/filler words. Preserve full sentence structure.
    Restructure to lead with task verb."""
    result = text

    # Remove politeness
    for pat in POLITENESS_PATTERNS:
        result = re.sub(pat, '', result, flags=re.IGNORECASE)

    # Remove filler words
    for word in FILLER_WORDS:
        result = re.sub(rf'\b{word}\b', '', result, flags=re.IGNORECASE)

    # Remove hedge phrases
    for pat in HEDGE_PHRASES:
        result = re.sub(pat, '', result, flags=re.IGNORECASE)

    # Clean up double spaces and leading punctuation
    result = re.sub(r'\s+', ' ', result).strip()
    result = re.sub(r'^\s*[,;]\s*', '', result)
    result = re.sub(r'\s+([,;.!?])', r'\1', result)
    result = re.sub(r'[,;]\s*[,;]', ',', result)

    # Capitalize first letter
    if result:
        result = result[0].upper() + result[1:]

    return result


# ---------------------------------------------------------------------------
# Strategy 2: SPACEMAN
# ---------------------------------------------------------------------------

def spaceman(text: str, nlp=None) -> str:
    """Remove stopwords, lemmatize, compress phrases, restructure into
    ROLE/TASK/INPUT/CONSTRAINTS/OUTPUT sections."""

    # First apply phrase compressions
    lower = text.lower()
    for phrase, replacement in PHRASE_COMPRESSIONS.items():
        lower = lower.replace(phrase, replacement)

    # Apply word compressions
    for word, replacement in WORD_COMPRESSIONS.items():
        lower = re.sub(rf'\b{re.escape(word)}\b', replacement, lower, flags=re.IGNORECASE)

    # Detect prompt engineering sections from original text
    role = _detect_role(text)
    output_fmt = _detect_output_format(text)
    examples = _detect_examples(text)
    constraints = _detect_constraints(text)

    # Strip detected sections from working text to avoid duplication
    if role:
        lower = re.sub(
            r"(?:you are|act as|behave as|role:?\s*)\s*(?:a |an )?.+?(?:\.|,)",
            '', lower, count=1, flags=re.IGNORECASE
        )
    if output_fmt:
        lower = re.sub(
            r"(?:present|return|output|format|respond|give)\s+(?:the\s+)?(?:results?\s+)?(?:as|in|with)\s+(?:a\s+)?.+?(?:\.|,|$)",
            '', lower, count=1, flags=re.IGNORECASE
        )

    # Remove politeness
    for pat in POLITENESS_PATTERNS:
        lower = re.sub(pat, '', lower, flags=re.IGNORECASE)

    # Remove filler
    for word in FILLER_WORDS:
        lower = re.sub(rf'\b{word}\b', '', lower, flags=re.IGNORECASE)

    # Remove hedge phrases
    for pat in HEDGE_PHRASES:
        lower = re.sub(pat, '', lower, flags=re.IGNORECASE)

    # Process with spaCy if available
    if nlp is not None:
        doc = nlp(lower)
        tokens = []
        for token in doc:
            word_lower = token.text.lower()
            # Always keep protected words
            if word_lower in PROTECTED_PATTERNS:
                tokens.append(token.lemma_.lower())
            # Remove stopwords (but not protected)
            elif word_lower in STOPWORDS:
                continue
            # Remove punctuation except sentence-final periods
            elif token.is_punct and token.text != '.':
                continue
            # Keep everything else, lemmatized
            else:
                tokens.append(token.lemma_.lower())
        core_text = ' '.join(tokens)
    else:
        # Fallback: regex-based stopword removal
        words = lower.split()
        core_text = ' '.join(
            w for w in words
            if w.lower() not in STOPWORDS or w.lower() in PROTECTED_PATTERNS
        )

    # Clean up
    core_text = re.sub(r'\s+', ' ', core_text).strip()
    core_text = re.sub(r'\s+\.', '.', core_text)

    # Build structured output
    parts = []
    if role:
        parts.append(f"ROLE: {role}")
    parts.append(f"TASK: {core_text}")
    if constraints:
        parts.append(f"CONSTRAINTS: {'; '.join(c.strip() for c in constraints)}")
    if output_fmt:
        parts.append(f"OUTPUT: {output_fmt}")
    if examples:
        parts.append(f"EXAMPLES: {examples}")

    return '. '.join(parts) + '.'


# ---------------------------------------------------------------------------
# Strategy 3: EXTREME
# ---------------------------------------------------------------------------

def extreme(text: str, nlp=None) -> str:
    """Extract only nouns/verbs/adjectives via POS tags. Wrap in structured template.
    Keywords-only mode."""

    role = _detect_role(text)
    output_fmt = _detect_output_format(text)
    examples = _detect_examples(text)
    constraints = _detect_constraints(text)

    # Apply word compressions first
    processed = text.lower()
    for word, replacement in WORD_COMPRESSIONS.items():
        processed = re.sub(rf'\b{re.escape(word)}\b', replacement, processed, flags=re.IGNORECASE)

    # Strip detected sections to avoid duplication
    if role:
        processed = re.sub(
            r"(?:you are|act as|behave as|role:?\s*)\s*(?:a |an )?.+?(?:\.|,)",
            '', processed, count=1, flags=re.IGNORECASE
        )
    if output_fmt:
        processed = re.sub(
            r"(?:present|return|output|format|respond|give)\s+(?:the\s+)?(?:results?\s+)?(?:as|in|with)\s+(?:a\s+)?.+?(?:\.|,|$)",
            '', processed, count=1, flags=re.IGNORECASE
        )

    if nlp is not None:
        doc = nlp(processed)
        keywords = []
        for token in doc:
            word_lower = token.text.lower()
            # Always keep protected
            if word_lower in PROTECTED_PATTERNS:
                keywords.append(token.lemma_.lower())
            # Keep nouns, verbs, adjectives, numbers
            elif token.pos_ in ('NOUN', 'PROPN', 'VERB', 'ADJ', 'NUM'):
                keywords.append(token.lemma_.lower())
        core_text = ' '.join(keywords)
    else:
        # Fallback: keep only capitalized words, long words, and protected
        words = processed.split()
        core_text = ' '.join(
            w for w in words
            if len(w) > 3 or w.lower() in PROTECTED_PATTERNS
        )

    # Clean
    core_text = re.sub(r'\s+', ' ', core_text).strip()

    # Build structured output
    parts = []
    if role:
        parts.append(f"ROLE: {role}")
    parts.append(f"TASK: {core_text}")
    if constraints:
        short_constraints = [c.split()[-3:] for c in constraints]  # last 3 words
        parts.append(f"CONSTRAINTS: {'; '.join(' '.join(w) for w in short_constraints)}")
    if output_fmt:
        parts.append(f"OUTPUT: {output_fmt}")
    if examples:
        parts.append(f"EXAMPLES: {examples}")

    return '. '.join(parts) + '.'


# ---------------------------------------------------------------------------
# Strategy 4: COMMAND
# ---------------------------------------------------------------------------

def command(text: str, nlp=None) -> str:
    """Full structured rewrite into clean imperative template.
    Most 'prompt-engineered' output."""

    role = _detect_role(text)
    output_fmt = _detect_output_format(text)
    examples = _detect_examples(text)
    constraints = _detect_constraints(text)

    # Build compressed task: strip fluff, keep verbs+objects, compress phrases
    processed = text
    # Strip role sentence
    if role:
        processed = re.sub(
            r"(?:you are|act as|behave as|role:?\s*)\s*(?:a |an )?.+?(?:\.|,)",
            '', processed, count=1, flags=re.IGNORECASE
        )
    # Strip output format sentence
    if output_fmt:
        processed = re.sub(
            r"(?:present|return|output|format|respond|give)\s+(?:the\s+)?(?:results?\s+)?(?:as|in|with)\s+(?:a\s+)?.+?(?:\.|,|$)",
            '', processed, count=1, flags=re.IGNORECASE
        )
    # Remove politeness
    for pat in POLITENESS_PATTERNS:
        processed = re.sub(pat, '', processed, flags=re.IGNORECASE)
    # Remove filler
    for word in FILLER_WORDS:
        processed = re.sub(rf'\b{word}\b', '', processed, flags=re.IGNORECASE)
    # Remove hedge phrases
    for pat in HEDGE_PHRASES:
        processed = re.sub(pat, '', processed, flags=re.IGNORECASE)
    # Compress phrases
    for phrase, replacement in PHRASE_COMPRESSIONS.items():
        processed = processed.lower().replace(phrase, replacement)
    for word, replacement in WORD_COMPRESSIONS.items():
        processed = re.sub(rf'\b{re.escape(word)}\b', replacement, processed, flags=re.IGNORECASE)

    # Use spaCy to extract verb-object pairs per sentence
    if nlp is not None:
        doc = nlp(processed)
        tasks = []
        for sent in doc.sents:
            parts = []
            for token in sent:
                w = token.text.lower()
                if w in STOPWORDS and w not in PROTECTED_PATTERNS:
                    continue
                if token.is_punct:
                    continue
                parts.append(token.lemma_.lower())
            if parts:
                tasks.append(' '.join(parts))
        core_task = '. '.join(tasks)
    else:
        words = processed.split()
        core_task = ' '.join(
            w for w in words
            if w.lower() not in STOPWORDS or w.lower() in PROTECTED_PATTERNS
        )

    core_task = re.sub(r'\s+', ' ', core_task).strip()

    # Build clean imperative template
    lines = []
    if role:
        lines.append(f"ROLE: {role}")
    lines.append(f"TASK: {core_task}")
    if constraints:
        lines.append(f"CONSTRAINTS: {'; '.join(c.strip() for c in constraints)}")
    if output_fmt:
        lines.append(f"OUTPUT: {output_fmt}")
    if examples:
        lines.append(f"EXAMPLES: {examples}")

    return '\n'.join(lines)


# ---------------------------------------------------------------------------
# Strategy map
# ---------------------------------------------------------------------------

STRATEGY_MAP = {
    "mild": mild,
    "spaceman": spaceman,
    "extreme": extreme,
    "command": command,
}
