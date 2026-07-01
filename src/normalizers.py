import re
import datetime
import logging

logger = logging.getLogger("Normalizers")

MONTH_MAP = {
    "jan": "01", "january": "01",
    "feb": "02", "february": "02",
    "mar": "03", "march": "03",
    "apr": "04", "april": "04",
    "may": "05",
    "jun": "06", "june": "06",
    "jul": "07", "july": "07",
    "aug": "08", "august": "08",
    "sep": "09", "sept": "09", "september": "09",
    "oct": "10", "october": "10",
    "nov": "11", "november": "11",
    "dec": "12", "december": "12"
}

COUNTRY_MAP = {
    "united states": "US", "usa": "US", "u.s.a.": "US", "u.s.": "US", "us": "US",
    "india": "IN", "ind": "IN", "in": "IN",
    "united kingdom": "GB", "uk": "GB", "great britain": "GB", "gb": "GB",
    "canada": "CA", "can": "CA", "ca": "CA",
    "germany": "DE", "deutschland": "DE", "de": "DE",
    "australia": "AU", "aus": "AU", "au": "AU",
}

SKILL_ALIASES = {
    "python3": "python",
    "python 3": "python",
    "py": "python",
    "reactjs": "react",
    "react.js": "react",
    "react js": "react",
    "javascript": "js",
    "typescript": "ts",
    "node.js": "nodejs",
    "node": "nodejs",
    "github": "git",
    "git version control": "git",
    "data structures": "algorithms",
    "dsa": "algorithms",
    "jupyter notebook": "jupyter"
}

def normalize_date(date_str: str) -> str:
    """
    Standardizes date strings (e.g. "Jan 2026", "2026-01-15", "01/2026", "2026") into YYYY-MM.
    Returns None for open-ended intervals (e.g. "Present", "Current", null, empty).
    """
    if not date_str:
        return None
    
    date_clean = date_str.strip().lower()
    if date_clean in ("present", "current", "now", "ongoing", "still employed", ""):
        return None

    # Match YYYY-MM-DD or YYYY/MM/DD
    match = re.search(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})", date_str)
    if match:
        year, month = match.group(1), match.group(2).zfill(2)
        return f"{year}-{month}"

    # Match MM/YYYY or MM-YYYY
    match = re.search(r"(\d{1,2})[-/](\d{4})", date_str)
    if match:
        month, year = match.group(1).zfill(2), match.group(2)
        return f"{year}-{month}"

    # Match YYYY-MM
    match = re.search(r"(\d{4})[-/](\d{1,2})", date_str)
    if match:
        year, month = match.group(1), match.group(2).zfill(2)
        return f"{year}-{month}"

    # Match "Month Year" or "Month, Year" (e.g. "Jan 2026", "January, 2026")
    match = re.search(r"([a-zA-Z]{3,})\s*,?\s*(\d{4})", date_str)
    if match:
        month_str, year = match.group(1).lower(), match.group(2)
        month_code = MONTH_MAP.get(month_str[:3], "01") # Fallback to Jan if unknown
        return f"{year}-{month_code}"

    # Match just YYYY
    match = re.search(r"\b(\d{4})\b", date_str)
    if match:
        return f"{match.group(1)}-01"

    # If completely unparseable, log and return original or None
    logger.debug(f"Unable to parse date string: {date_str}. Returning None.")
    return None

def normalize_phone(phone_str: str) -> str:
    """
    Standardizes a phone string into E.164 format (+[country_code][number]).
    Example: "+1 (555) 019-2834" -> "+15550192834"
    """
    if not phone_str:
        return None
        
    cleaned = re.sub(r"[^\d+]", "", phone_str.strip())
    
    if not cleaned:
        return None
        
    # If it already has +, just return cleaned digits
    if cleaned.startswith("+"):
        return cleaned
        
    # If 10 digits, prepend +1 (US/Canada default)
    if len(cleaned) == 10:
        return f"+1{cleaned}"
        
    # If 11 digits starting with 1, prepend +
    if len(cleaned) == 11 and cleaned.startswith("1"):
        return f"+{cleaned}"
        
    # Otherwise, assume it needs a + prefix if it seems to contain country code
    return f"+{cleaned}"

def normalize_country(country_str: str) -> str:
    """
    Standardizes country string to ISO-3166-1 alpha-2 code.
    Example: "United States" -> "US", "India" -> "IN".
    """
    if not country_str:
        return None
    cleaned = country_str.strip().lower()
    
    # Check map
    if cleaned in COUNTRY_MAP:
        return COUNTRY_MAP[cleaned]
        
    # Check if already 2-char code
    if len(cleaned) == 2:
        return country_str.strip().upper()
        
    # Substring search as fallback
    for name, code in COUNTRY_MAP.items():
        if name in cleaned or cleaned in name:
            return code
            
    return None

def canonicalize_skill(skill_str: str) -> str:
    """
    Standardizes skill names to a canonical form.
    Example: "python3" -> "python", "ReactJS" -> "react".
    """
    if not skill_str:
        return ""
    cleaned = skill_str.strip().lower()
    # Remove dots or special suffixes for normalization
    cleaned = re.sub(r"\s+", " ", cleaned)
    
    # Check aliases
    if cleaned in SKILL_ALIASES:
        return SKILL_ALIASES[cleaned]
        
    # Check substring matches
    for raw, canonical in SKILL_ALIASES.items():
        if raw == cleaned:
            return canonical
            
    return cleaned

def normalize_email(email_str: str) -> str:
    """
    Standardizes email addresses.
    Example: "patlollasindu@@@gmail.com" -> "patlollasindu@gmail.com"
    """
    if not email_str:
        return None
    # Strip whitespace, lowercase, and resolve multiple '@' symbols
    cleaned = email_str.strip().lower()
    cleaned = re.sub(r"@+", "@", cleaned)
    return cleaned

