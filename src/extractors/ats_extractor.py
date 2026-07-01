import logging
import re
import datetime
from src.normalizers import normalize_date, normalize_phone, normalize_country, canonicalize_skill, normalize_email

logger = logging.getLogger("ATSExtractor")

def parse_address(address_str: str) -> dict:
    """
    Parses a comma-separated address string into city, region, and standardized country.
    E.g. "Hyderabad, Telangana, India" -> {city: "Hyderabad", region: "Telangana", country: "IN"}
    """
    location = {"city": None, "region": None, "country": None}
    if not address_str:
        return location
    
    parts = [p.strip() for p in address_str.split(",")]
    if len(parts) >= 3:
        location["city"] = parts[0]
        location["region"] = parts[1]
        location["country"] = normalize_country(parts[-1])
    elif len(parts) == 2:
        location["city"] = parts[0]
        location["country"] = normalize_country(parts[1])
    elif len(parts) == 1:
        # Check if country or city
        code = normalize_country(parts[0])
        if code:
            location["country"] = code
        else:
            location["city"] = parts[0]
            
    return location

def parse_links(links_list: list) -> dict:
    """
    Parses a list of URLs into linkedin, github, portfolio, and other link categories.
    """
    links = {"linkedin": None, "github": None, "portfolio": None, "other": []}
    if not links_list:
        return links
        
    for link in links_list:
        if not link or not isinstance(link, str):
            continue
        link_lower = link.lower()
        if "linkedin.com" in link_lower:
            links["linkedin"] = link
        elif "github.com" in link_lower:
            links["github"] = link
        elif "portfolio" in link_lower or "personal" in link_lower:
            links["portfolio"] = link
        else:
            links["other"].append(link)
            
    return links

def extract_ats(ats_data: dict) -> dict:
    """
    Extracts raw ATS data and maps it to the intermediate canonical schema.
    Handles missing or null keys gracefully.
    """
    if not ats_data:
        return {}

    # Candidate ID
    candidate_id = ats_data.get("id")
    
    # Personal Info nested dictionary
    personal_info = ats_data.get("personal_info") or {}
    full_name = personal_info.get("name")
    
    # Email
    emails = []
    email = personal_info.get("email")
    if email:
        norm_email = normalize_email(email)
        if norm_email:
            emails.append(norm_email)
        
    # Phone
    phones = []
    phone = personal_info.get("phone")
    if phone:
        norm_ph = normalize_phone(phone)
        if norm_ph:
            phones.append(norm_ph)
            
    # Address/Location
    address = personal_info.get("address")
    location = parse_address(address)
    
    # Links
    social_links = personal_info.get("social_links") or []
    if not social_links:
        for key in ["linkedin", "github", "portfolio", "website"]:
            val = personal_info.get(key)
            if val:
                social_links.append(val)
    links = parse_links(social_links)
    
    # Headline
    headline = personal_info.get("headline")
    
    # Work Experience
    raw_history = ats_data.get("work_history") or []
    experience = []
    for exp in raw_history:
        company = exp.get("company_name")
        title = exp.get("role_title")
        start = normalize_date(exp.get("start_date"))
        end = normalize_date(exp.get("end_date"))
        summary = exp.get("duties")
        experience.append({
            "company": company,
            "title": title,
            "start": start,
            "end": end,
            "summary": summary
        })
        
    # Years of experience calculation
    years_experience = 0.0
    for exp in experience:
        start_str = exp["start"]
        end_str = exp["end"]
        if start_str:
            try:
                sy, sm = map(int, start_str.split("-"))
                if end_str:
                    ey, em = map(int, end_str.split("-"))
                else:
                    # Present
                    now = datetime.datetime.now()
                    ey, em = now.year, now.month
                months = (ey - sy) * 12 + (em - sm)
                if months > 0:
                    years_experience += months / 12.0
            except Exception as e:
                logger.debug(f"Error computing experience duration: {e}")
                
    years_experience = round(years_experience, 1) if years_experience > 0 else None
    
    # Education
    raw_education = ats_data.get("education_history") or []
    education = []
    for edu in raw_education:
        institution = edu.get("college")
        degree = edu.get("degree_name")
        field = edu.get("branch")
        
        # End year
        end_yr_str = edu.get("graduation_year")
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
        
    # Skills
    raw_skills = ats_data.get("candidate_skills") or []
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
        "years_experience": years_experience,
        "skills": list(set(skills)), # deduplicate raw skills
        "experience": experience,
        "education": education
    }
