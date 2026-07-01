import logging
import re
import datetime
import hashlib
import urllib.request
import urllib.error
import json
from src.normalizers import normalize_phone, normalize_country, canonicalize_skill, normalize_email

logger = logging.getLogger("GitHubExtractor")

GITHUB_API = "https://api.github.com"


def fetch_github_data(github_url: str) -> dict:
    """
    Fetches real data from the GitHub API given a GitHub profile URL.
    This is the unstructured data source — raw API responses are converted
    into a structured JSON representation.

    Uses a local file cache in `sample_data/github_profiles.json` to prevent
    hitting GitHub API rate limits (60 unauthenticated requests/hour).
    """
    if not github_url:
        return {}

    # Extract username from URL
    username = _extract_github_username(github_url)
    if not username:
        logger.error(f"Could not extract GitHub username from URL: {github_url}")
        return {}

    # Resolve absolute path to the cache file
    import os
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    cache_path = os.path.join(project_root, "github_sample_data", "github_profiles.json")
    
    # Load cache
    cache = {}
    if os.path.exists(cache_path):
        try:
            with open(cache_path, "r", encoding="utf-8") as f:
                cache = json.load(f)
        except Exception as e:
            logger.warning(f"Failed to load GitHub profiles cache: {e}")

    # Check cache first
    if username in cache:
        logger.info(f"Cache hit: Using cached GitHub profile for username '{username}'")
        cached_data = cache[username]
        user_data = cached_data.get("user_api")
        repos_data = cached_data.get("repos_api") or []
    else:
        logger.info(f"Cache miss: Fetching remote data from GitHub API for '{username}'")
        # Fetch user profile
        user_data = _fetch_json(f"{GITHUB_API}/users/{username}")
        if not user_data:
            logger.error(f"Failed to fetch GitHub user profile for: {username}")
            return {}

        logger.info(f"Fetched GitHub user profile for: {username}")

        # Fetch repos
        repos_data = _fetch_json(f"{GITHUB_API}/users/{username}/repos?per_page=100&sort=updated")
        if repos_data is None:
            repos_data = []

        logger.info(f"Fetched {len(repos_data)} repos for: {username}")
        
        # Save to cache
        cache[username] = {
            "user_api": user_data,
            "repos_api": repos_data
        }
        try:
            os.makedirs(os.path.dirname(cache_path), exist_ok=True)
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(cache, f, indent=2)
            logger.info(f"Cached GitHub profile for '{username}' to: {cache_path}")
        except Exception as e:
            logger.warning(f"Failed to save GitHub cache: {e}")

    # Build structured representation from the unstructured API data
    structured = _convert_to_structured(user_data, repos_data, github_url)
    return structured


def _extract_github_username(url: str) -> str:
    """Extract username from a GitHub URL like https://github.com/Sinduvsp05"""
    url = url.strip().rstrip("/")
    # Match github.com/<username> pattern
    match = re.search(r"github\.com/([A-Za-z0-9_-]+)/?$", url)
    if match:
        return match.group(1)
    return None


def _fetch_json(url: str):
    """Fetch JSON from a URL using urllib (no external dependencies)."""
    try:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 CandidateTransformer/1.0",
                "Accept": "application/vnd.github.v3+json"
            }
        )
        with urllib.request.urlopen(req, timeout=15) as response:
            raw = response.read().decode("utf-8")
            return json.loads(raw)
    except urllib.error.HTTPError as e:
        logger.warning(f"HTTP error fetching {url}: {e}")
        return None
    except urllib.error.URLError as e:
        logger.warning(f"URL error fetching {url}: {e}")
        return None
    except Exception as e:
        logger.warning(f"Unexpected error fetching {url}: {e}")
        return None


def _parse_bio(bio: str) -> dict:
    """
    Parse unstructured bio text to extract structured information.
    GitHub bios are freeform text — this converts them to structured fields.
    """
    result = {"education_hint": None, "role_hint": None}
    if not bio:
        return result

    # Try to extract education info (e.g., "B.Tech in AI and ML at Vardhaman College")
    edu_match = re.search(
        r"(B\.?Tech|M\.?Tech|B\.?Sc|M\.?Sc|B\.?E|M\.?E|Ph\.?D|Bachelor|Master)[^\n]*",
        bio, re.IGNORECASE
    )
    if edu_match:
        result["education_hint"] = edu_match.group(0).strip()

    # Try to extract role (e.g., "Software Developer", "Engineer")
    role_match = re.search(
        r"(Software\s*Developer|Engineer|Developer|Data\s*Scientist|ML\s*Engineer|AI\s*Developer|Intern)",
        bio, re.IGNORECASE
    )
    if role_match:
        result["role_hint"] = role_match.group(0).strip()

    return result


def _convert_to_structured(user_data: dict, repos_data: list, original_url: str) -> dict:
    """
    Convert raw unstructured GitHub API data into a structured JSON profile.

    The GitHub API returns unstructured data (freeform bio, repo metadata, etc.).
    This function transforms it into a structured candidate profile format
    that can be used by the pipeline's extractor and merger steps.
    """
    # Basic profile info
    name = user_data.get("name") or user_data.get("login")
    bio = user_data.get("bio") or ""
    location = user_data.get("location")
    email = user_data.get("email")
    blog = user_data.get("blog")
    html_url = user_data.get("html_url") or original_url

    # Parse the unstructured bio text
    bio_parsed = _parse_bio(bio)

    # Extract languages/skills from repos (unstructured -> structured)
    languages = set()
    project_names = []
    for repo in repos_data:
        lang = repo.get("language")
        if lang:
            languages.add(lang)
        # Collect topics as skills too
        topics = repo.get("topics") or []
        for t in topics:
            if t not in ("config", "github-config"):
                languages.add(t)
        # Track project names
        repo_name = repo.get("name")
        if repo_name and repo_name != user_data.get("login"):
            desc = repo.get("description") or ""
            project_names.append({"name": repo_name, "description": desc, "language": lang})

    # Build the structured profile
    structured = {
        "profile": {
            "name": name,
            "headline": bio_parsed.get("role_hint"),
            "bio_raw": bio,
            "url": html_url,
            "location_summary": location,
            "contact": {
                "email": email,
                "phone": None
            },
            "experience_history": [],
            "education_history": [],
            "skills": sorted(list(languages)),
            "projects": project_names
        },
        "source_type": "github",
        "unstructured_raw": {
            "user_api": user_data,
            "repos_api": repos_data
        }
    }

    # If the bio contains education hints, try to parse them
    if bio_parsed.get("education_hint"):
        edu_text = bio_parsed["education_hint"]
        # Try to parse "B.Tech in AI and ML (2022-2026) at Vardhaman College"
        edu_entry = {"institution": None, "degree": None, "field": None, "end_year": None}

        degree_match = re.search(r"(B\.?Tech|M\.?Tech|B\.?Sc|M\.?Sc|B\.?E|M\.?E|Ph\.?D|Bachelor|Master)", edu_text, re.IGNORECASE)
        if degree_match:
            edu_entry["degree"] = degree_match.group(0)

        field_match = re.search(r"(?:in|of)\s+(.+?)(?:\s*\(|\s*at\s|\s*$)", edu_text, re.IGNORECASE)
        if field_match:
            edu_entry["field"] = field_match.group(1).strip()

        inst_match = re.search(r"(?:at|@)\s+(.+?)(?:\s*$|\s*\.)", edu_text, re.IGNORECASE)
        if inst_match:
            edu_entry["institution"] = inst_match.group(1).strip()

        year_match = re.search(r"\b(20\d{2})\b", edu_text)
        if year_match:
            # Take the last year found as end year
            all_years = re.findall(r"\b(20\d{2})\b", edu_text)
            if all_years:
                edu_entry["end_year"] = str(max(int(y) for y in all_years))

        if any(edu_entry.values()):
            structured["profile"]["education_history"].append(edu_entry)

    return structured


def extract_github(gh_data: dict) -> dict:
    """
    Extracts GitHub JSON data and maps it to the intermediate canonical schema.
    This takes the structured profile (converted from unstructured GitHub API data)
    and maps it to the same canonical format used by ATS and LinkedIn extractors.
    """
    if not gh_data:
        return {}

    profile = gh_data.get("profile") or {}

    full_name = profile.get("name")
    headline = profile.get("headline")
    profile_url = profile.get("url")

    # Generate ID based on URL hash
    candidate_id = None
    if profile_url:
        candidate_id = "GH-" + hashlib.md5(profile_url.encode("utf-8")).hexdigest()[:8].upper()
    else:
        candidate_id = "GH-UNKNOWN"

    # Links
    links = {"linkedin": None, "github": profile_url, "portfolio": None, "other": []}

    # Contact
    contact = profile.get("contact") or {}
    emails = []
    email = contact.get("email")
    if email:
        norm_email = normalize_email(email)
        if norm_email:
            emails.append(norm_email)

    phones = []
    phone = contact.get("phone")
    if phone:
        norm_ph = normalize_phone(phone)
        if norm_ph:
            phones.append(norm_ph)

    # Location
    location_str = profile.get("location_summary")
    location = _parse_github_location(location_str)

    # Experience (GitHub doesn't have work history but may have project-based entries)
    experience = []

    # Education
    raw_education = profile.get("education_history") or []
    education = []
    for edu in raw_education:
        institution = edu.get("institution")
        degree = edu.get("degree")
        field = edu.get("field")

        end_yr_str = edu.get("end_year")
        end_year = None
        if end_yr_str:
            match = re.search(r"\b(\d{4})\b", str(end_yr_str))
            if match:
                end_year = int(match.group(1))

        education.append({
            "institution": institution,
            "degree": degree,
            "field": field,
            "end_year": end_year
        })

    # Skills (from repo languages + topics)
    raw_skills = profile.get("skills") or []
    skills = []
    for sk in raw_skills:
        canon_sk = canonicalize_skill(sk)
        if canon_sk:
            skills.append(canon_sk)

    return {
        "candidate_id": candidate_id,
        "full_name": full_name,
        "emails": emails,
        "phones": phones,
        "location": location,
        "links": links,
        "headline": headline,
        "years_experience": None,
        "skills": list(set(skills)),
        "experience": experience,
        "education": education
    }


def _parse_github_location(location_str: str) -> dict:
    """Parse GitHub location string into structured location dict."""
    location = {"city": None, "region": None, "country": None}
    if not location_str:
        return location

    parts = [p.strip() for p in location_str.split(",")]
    if len(parts) >= 3:
        location["city"] = parts[0]
        location["region"] = parts[1]
        location["country"] = normalize_country(parts[-1])
    elif len(parts) == 2:
        location["city"] = parts[0]
        location["country"] = normalize_country(parts[1])
    elif len(parts) == 1:
        code = normalize_country(parts[0])
        if code:
            location["country"] = code
        else:
            location["city"] = parts[0]

    return location
