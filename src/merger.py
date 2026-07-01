import logging
import re
from src.normalizers import canonicalize_skill

logger = logging.getLogger("Merger")

def levenshtein_distance(s1: str, s2: str) -> int:
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)
    if len(s2) == 0:
        return len(s1)
    
    previous_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row
    return previous_row[-1]

def string_similarity(s1: str, s2: str) -> float:
    if not s1 or not s2:
        return 0.0
    s1_clean = re.sub(r"[^\w]", "", s1.lower())
    s2_clean = re.sub(r"[^\w]", "", s2.lower())
    if not s1_clean or not s2_clean:
        return 0.0
    if s1_clean == s2_clean:
        return 1.0
    dist = levenshtein_distance(s1_clean, s2_clean)
    max_len = max(len(s1_clean), len(s2_clean))
    return 1.0 - (dist / max_len)

def are_same_candidate(ats: dict, li: dict) -> bool:
    """
    Entity Resolution: Evaluates if ATS and second-source profiles match.
    Uses primary keys (email, phone) or secondary keys (name similarity + location/company).
    """
    if not ats or not li:
        return False
        
    # Match on emails
    ats_emails = [e.lower().strip() for e in ats.get("emails", []) if e]
    li_emails = [e.lower().strip() for e in li.get("emails", []) if e]
    if set(ats_emails) & set(li_emails):
        return True
        
    # Match on phone
    ats_phones = [p.strip() for p in ats.get("phones", []) if p]
    li_phones = [p.strip() for p in li.get("phones", []) if p]
    if set(ats_phones) & set(li_phones):
        return True
        
    # Match on Name Similarity (>= 0.90) + Country Match (relaxed if one is missing)
    ats_name = ats.get("full_name")
    li_name = li.get("full_name")
    
    # Direct similarity check
    sim = string_similarity(ats_name, li_name)
    
    # Also check with reversed name parts (handles "First Last" vs "LAST FIRST")
    if sim < 0.90 and ats_name and li_name:
        ats_parts = sorted(ats_name.lower().split())
        li_parts = sorted(li_name.lower().split())
        if ats_parts == li_parts:
            sim = 1.0
        else:
            reversed_name = " ".join(reversed(li_name.split()))
            reversed_sim = string_similarity(ats_name, reversed_name)
            sim = max(sim, reversed_sim)
    
    if sim >= 0.90:
        ats_country = (ats.get("location") or {}).get("country")
        li_country = (li.get("location") or {}).get("country")
        # If both have country, they must match
        if ats_country and li_country:
            if ats_country == li_country:
                return True
        else:
            # If one source has no country (e.g., GitHub), name match alone is sufficient
            return True
            
    return False

def merge_field(field_name: str, ats_val, second_val, priority="ATS", second_source_name="GitHub"):
    """
    Merges a field value between ATS and the second source based on priority,
    assigning confidence and writing a provenance record.
    """
    # Case 1: Both missing
    if not ats_val and not second_val:
        return None, 0.0, {
            "field": field_name,
            "source": "None",
            "method": "Missing in both sources"
        }
        
    # Case 2: ATS only
    if ats_val and not second_val:
        return ats_val, 0.7, {
            "field": field_name,
            "source": "ATS",
            "method": "Extracted from single source"
        }
        
    # Case 3: Second source only
    if second_val and not ats_val:
        return second_val, 0.7, {
            "field": field_name,
            "source": second_source_name,
            "method": "Extracted from single source"
        }
        
    # Case 4: Both have values
    # Let's check if they match (case-insensitive string match or structural match)
    is_match = False
    if isinstance(ats_val, str) and isinstance(second_val, str):
        is_match = (ats_val.strip().lower() == second_val.strip().lower())
    elif isinstance(ats_val, dict) and isinstance(second_val, dict):
        is_match = (ats_val == second_val)
    else:
        is_match = (ats_val == second_val)
        
    if is_match:
        return ats_val, 1.0, {
            "field": field_name,
            "source": f"ATS & {second_source_name}",
            "method": "Corroborated by both sources"
        }
    else:
        # Conflict! Resolve based on priority
        winner = ats_val if priority == "ATS" else second_val
        loser_src = second_source_name if priority == "ATS" else "ATS"
        # Push back: confidence degrades to 0.4 due to active conflict
        return winner, 0.4, {
            "field": field_name,
            "source": priority if priority == "ATS" else second_source_name,
            "method": f"Conflict resolved; discarded value from {loser_src}"
        }

def merge_candidates(ats: dict, second: dict, second_source_name: str = "GitHub") -> dict:
    """
    Merges resolved ATS and second-source records into a single canonical candidate profile.
    Populates provenance logs and field-level/overall confidence scores.
    """
    ssn = second_source_name
    
    if not ats:
        return fill_single_source(second, ssn)
    if not second:
        return fill_single_source(ats, "ATS")
        
    merged = {}
    provenance = []
    confidences = {}
    
    # 1. Candidate ID
    merged["candidate_id"] = ats.get("candidate_id") or second.get("candidate_id")
    
    # 2. Full Name (Priority: ATS)
    val, conf, prov = merge_field("full_name", ats.get("full_name"), second.get("full_name"), priority="ATS", second_source_name=ssn)
    merged["full_name"] = val
    confidences["full_name"] = conf
    provenance.append(prov)
    
    # 3. Emails (Union lists)
    all_emails = sorted(list(set(ats.get("emails", []) + second.get("emails", []))))
    merged["emails"] = all_emails
    if set(ats.get("emails", [])) == set(second.get("emails", [])) and all_emails:
        conf = 1.0
        method = "Corroborated by both sources"
    elif ats.get("emails") and second.get("emails"):
        conf = 0.4 # Conflict in lists
        method = "Conflict resolved via union of emails"
    else:
        conf = 0.7
        method = "Extracted from single source"
    confidences["emails"] = conf
    provenance.append({"field": "emails", "source": f"ATS & {ssn}" if ats.get("emails") and second.get("emails") else ("ATS" if ats.get("emails") else ssn), "method": method})
    
    # 4. Phones (Union lists)
    all_phones = sorted(list(set(ats.get("phones", []) + second.get("phones", []))))
    merged["phones"] = all_phones
    if set(ats.get("phones", [])) == set(second.get("phones", [])) and all_phones:
        conf = 1.0
        method = "Corroborated by both sources"
    elif ats.get("phones") and second.get("phones"):
        conf = 0.4
        method = "Conflict resolved via union of phones"
    else:
        conf = 0.7
        method = "Extracted from single source"
    confidences["phones"] = conf
    provenance.append({"field": "phones", "source": f"ATS & {ssn}" if ats.get("phones") and second.get("phones") else ("ATS" if ats.get("phones") else ssn), "method": method})
    
    # 5. Location (Priority: ATS)
    ats_loc = ats.get("location") or {}
    sec_loc = second.get("location") or {}
    location = {
        "city": ats_loc.get("city") or sec_loc.get("city"),
        "region": ats_loc.get("region") or sec_loc.get("region"),
        "country": ats_loc.get("country") or sec_loc.get("country")
    }
    merged["location"] = location
    val, conf, prov = merge_field("location", ats_loc if any(ats_loc.values()) else None, sec_loc if any(sec_loc.values()) else None, priority="ATS", second_source_name=ssn)
    # Restore actual merged dict rather than the selected raw dict
    merged["location"] = location
    confidences["location"] = conf
    provenance.append(prov)
    
    # 6. Links (Merge dictionary keys)
    ats_links = ats.get("links") or {}
    sec_links = second.get("links") or {}
    links = {
        "linkedin": ats_links.get("linkedin") or sec_links.get("linkedin"),
        "github": ats_links.get("github") or sec_links.get("github"),
        "portfolio": ats_links.get("portfolio") or sec_links.get("portfolio"),
        "other": sorted(list(set((ats_links.get("other") or []) + (sec_links.get("other") or []))))
    }
    merged["links"] = links
    val, conf, prov = merge_field("links", ats_links if any(ats_links.values()) else None, sec_links if any(sec_links.values()) else None, priority=ssn, second_source_name=ssn)
    # Restore links
    merged["links"] = links
    confidences["links"] = conf
    provenance.append(prov)
    
    # 7. Headline (Priority: second source)
    val, conf, prov = merge_field("headline", ats.get("headline"), second.get("headline"), priority=ssn, second_source_name=ssn)
    merged["headline"] = val
    confidences["headline"] = conf
    provenance.append(prov)
    
    # 8. Years Experience (Priority: ATS since GitHub doesn't have this)
    val, conf, prov = merge_field("years_experience", ats.get("years_experience"), second.get("years_experience"), priority="ATS", second_source_name=ssn)
    merged["years_experience"] = val
    confidences["years_experience"] = conf
    provenance.append(prov)
    
    # 9. Skills - Merge and assign confidence and sources per skill
    ats_sk = set(ats.get("skills", []))
    sec_sk = set(second.get("skills", []))
    all_skills = sorted(list(ats_sk | sec_sk))
    
    skills_merged = []
    for sk in all_skills:
        sources = []
        if sk in ats_sk:
            sources.append("ATS")
        if sk in sec_sk:
            sources.append(ssn)
            
        # Skill confidence assignment
        skill_conf = 1.0 if len(sources) == 2 else 0.7
        skills_merged.append({
            "name": sk,
            "confidence": skill_conf,
            "sources": sources
        })
    merged["skills"] = skills_merged
    confidences["skills"] = 1.0 if ats_sk == sec_sk and all_skills else (0.7 if ats_sk and sec_sk else 0.5)
    provenance.append({
        "field": "skills",
        "source": f"ATS & {ssn}" if ats_sk and sec_sk else ("ATS" if ats_sk else ssn),
        "method": "Merged skill lists and resolved synonyms"
    })
    
    # 10. Experience (Merge lists)
    ats_exp = ats.get("experience", [])
    sec_exp = second.get("experience", [])
    experience = merge_experience_lists(ats_exp, sec_exp)
    merged["experience"] = experience
    confidences["experience"] = 1.0 if ats_exp == sec_exp and experience else (0.7 if ats_exp and sec_exp else 0.5)
    provenance.append({
        "field": "experience",
        "source": f"ATS & {ssn}" if ats_exp and sec_exp else ("ATS" if ats_exp else ssn),
        "method": "Merged work histories based on company name similarity"
    })
    
    # 11. Education (Merge lists)
    ats_edu = ats.get("education", [])
    sec_edu = second.get("education", [])
    education = merge_education_lists(ats_edu, sec_edu)
    merged["education"] = education
    confidences["education"] = 1.0 if ats_edu == sec_edu and education else (0.7 if ats_edu and sec_edu else 0.5)
    provenance.append({
        "field": "education",
        "source": f"ATS & {ssn}" if ats_edu and sec_edu else ("ATS" if ats_edu else ssn),
        "method": "Merged academic histories based on college name similarity"
    })
    
    # Metadata calculations
    merged["provenance"] = provenance
    valid_confidences = [c for c in confidences.values() if c > 0]
    merged["overall_confidence"] = round(sum(valid_confidences) / len(valid_confidences), 2) if valid_confidences else 0.0
    
    return merged

def fill_single_source(profile: dict, source_name: str) -> dict:
    """
    Constructs a merged record from a single source when the other source is absent.
    Assumes standard 0.7 confidence across fields and single-source provenance.
    """
    merged = {}
    provenance = []
    
    # Direct mapping
    for field in ["candidate_id", "full_name", "emails", "phones", "location", "links", "headline", "years_experience"]:
        merged[field] = profile.get(field)
        if profile.get(field):
            provenance.append({
                "field": field,
                "source": source_name,
                "method": "Extracted from single source"
            })
            
    # Skills mapping
    skills = []
    for sk in profile.get("skills", []):
        skills.append({
            "name": sk,
            "confidence": 0.7,
            "sources": [source_name]
        })
    merged["skills"] = skills
    if skills:
        provenance.append({
            "field": "skills",
            "source": source_name,
            "method": "Extracted from single source"
        })
        
    merged["experience"] = profile.get("experience", [])
    if merged["experience"]:
        provenance.append({
            "field": "experience",
            "source": source_name,
            "method": "Extracted from single source"
        })
        
    merged["education"] = profile.get("education", [])
    if merged["education"]:
        provenance.append({
            "field": "education",
            "source": source_name,
            "method": "Extracted from single source"
        })
        
    merged["provenance"] = provenance
    merged["overall_confidence"] = 0.7
    return merged

def merge_experience_lists(ats_exp: list, li_exp: list) -> list:
    """
    Merges two lists of experience dictionaries, deduping overlapping roles by company name.
    """
    merged_list = []
    li_visited = set()
    
    for ae in ats_exp:
        ae_company = ae.get("company")
        # Search for a matching entry in LinkedIn list
        match_le = None
        for i, le in enumerate(li_exp):
            if i in li_visited:
                continue
            le_company = le.get("company")
            if string_similarity(ae_company, le_company) >= 0.80:
                match_le = le
                li_visited.add(i)
                break
                
        if match_le:
            # Overlap! Merge ae and match_le
            # Prefer LinkedIn for Title and Summary/Description
            merged_list.append({
                "company": match_le.get("company") or ae.get("company"),
                "title": match_le.get("title") or ae.get("title"),
                "start": match_le.get("start") or ae.get("start"),
                "end": match_le.get("end") or ae.get("end"),
                "summary": match_le.get("summary") or ae.get("summary")
            })
        else:
            merged_list.append(ae)
            
    # Add remaining LinkedIn entries
    for i, le in enumerate(li_exp):
        if i not in li_visited:
            merged_list.append(le)
            
    return merged_list

def merge_education_lists(ats_edu: list, li_edu: list) -> list:
    """
    Merges academic history dictionaries by college name similarity.
    """
    merged_list = []
    li_visited = set()
    
    for ae in ats_edu:
        ae_inst = ae.get("institution")
        match_le = None
        for i, le in enumerate(li_edu):
            if i in li_visited:
                continue
            le_inst = le.get("institution")
            if string_similarity(ae_inst, le_inst) >= 0.75:
                match_le = le
                li_visited.add(i)
                break
                
        if match_le:
            # Merge: Prefer ATS for education field and end_year details
            merged_list.append({
                "institution": ae.get("institution") or match_le.get("institution"),
                "degree": ae.get("degree") or match_le.get("degree"),
                "field": ae.get("field") or match_le.get("field"),
                "end_year": ae.get("end_year") or match_le.get("end_year")
            })
        else:
            merged_list.append(ae)
            
    for i, le in enumerate(li_edu):
        if i not in li_visited:
            merged_list.append(le)
            
    return merged_list
