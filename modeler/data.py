"""
Fault categorization — shared helpers used by all ingestion sources (Sentry).

Data ingestion happens exclusively through the Sentry connector
(`modeler/sentry.py`), which calls `load_fault_categories()` and
`categorize_description()` to assign fault categories to incoming events.
"""

from functools import lru_cache
from pathlib import Path
import logging
import re

logger = logging.getLogger(__name__)

# Single label used for events that match no taxonomy rule.
UNCATEGORIZED = "Uncategorized"

# A word starts or ends at a non-alphanumeric character or a camelCase hump (DatabaseTimeout, IOException).
_HUMP = r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])"
_WORD_START = rf"(?:(?<![A-Za-z0-9])|{_HUMP})"
_WORD_END = rf"(?:(?![A-Za-z0-9])|{_HUMP})"


@lru_cache(maxsize=1024)
def _keyword_pattern(keywords: frozenset) -> "re.Pattern":
    parts = []
    for kw in sorted(keywords):
        body = f"(?i:{re.escape(kw)})"
        if len(kw) <= 5 and kw[0].isalnum():
            body = _WORD_START + body
        if len(kw) <= 3 and kw[-1].isalnum():
            body += _WORD_END
        parts.append(body)
    return re.compile("|".join(parts))


def matches_keywords(desc: str, keywords) -> bool:
    """True when ``desc`` contains one of ``keywords`` (case-insensitive).

    Short keywords would otherwise match inside unrelated words ("io" in
    "Validation"): up to 3 characters must be a whole word, 4-5 characters must
    start a word, longer ones match anywhere.
    """
    return bool(keywords) and _keyword_pattern(frozenset(keywords)).search(str(desc)) is not None


class TaxonomyError(Exception):
    """Raised when the fault taxonomy file is missing, unreadable or empty."""


def parse_fault_categories(text: str):
    """Parse taxonomy text into a list of (category_name, {keywords}) tuples.

    Format (one rule per line; '#' starts a comment line):
        Category [keyword1, keyword2, keyword3]

    Category names must not contain ',' (categories are joined with ", "
    downstream); such a name raises TaxonomyError.
    """
    categories = []
    for lineno, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith('#') or '[' not in line:
            continue
        cat_name, rest = line.split('[', 1)
        cat_name = cat_name.strip()
        if ',' in cat_name:
            raise TaxonomyError(f"Category name {cat_name!r} on line {lineno} must not contain ','")
        keywords = frozenset(k.strip().lower() for k in rest.rstrip(']').split(',') if k.strip())
        if cat_name and keywords:
            categories.append((cat_name, keywords))
    return categories


def load_fault_categories(config_path: Path):
    """Load the fault taxonomy from a config file.

    Returns a non-empty list of (category_name, {keywords}) tuples.

    Raises:
        TaxonomyError: if the file is missing, unreadable, or defines no
            categories. Callers must surface this instead of silently
            categorising every event as Uncategorized.
    """
    config_path = Path(config_path)
    if not config_path.is_file():
        raise TaxonomyError(f"Taxonomy file not found: {config_path}")
    try:
        text = config_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise TaxonomyError(f"Taxonomy file {config_path} is unreadable: {e}") from e
    categories = parse_fault_categories(text)
    if not categories:
        raise TaxonomyError(f"Taxonomy file {config_path} defines no categories")
    logger.info("Loaded %d fault categories from %s", len(categories), config_path)
    return categories


def categorize_description(desc: str, categories, multi_label: bool = False):
    """Categorize a failure description against the loaded taxonomy.

    Args:
        desc:        failure description text (may be None/empty)
        categories:  list of (category_name, {keywords}) from load_fault_categories
        multi_label: if True, return a list of all matching categories

    Returns:
        A single category string (multi_label=False) or a list (multi_label=True).
        Events matching no rule get UNCATEGORIZED.
    """
    matches = []
    if categories and desc:
        matches = [cat_name for cat_name, kws in categories if matches_keywords(desc, kws)]
    if multi_label:
        return matches or [UNCATEGORIZED]
    return matches[0] if matches else UNCATEGORIZED
