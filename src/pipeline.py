import logging
from src.ingestion import load_source
from src.extractors.ats_extractor import extract_ats
from src.extractors.github_extractor import extract_github
from src.merger import are_same_candidate, merge_candidates, fill_single_source
from src.projector import project_profile
from src.validator import validate_projected

logger = logging.getLogger("Pipeline")

def run_pipeline(ats_input: str, github_input: str, config: dict) -> dict:
    """
    Orchestrates the entire candidate data transformation pipeline:
    Ingestion -> Extraction -> Merging -> Projection -> Validation

    Sources:
      - ats_input: Structured data source (ATS JSON file)
      - github_input: Unstructured data source (GitHub structured JSON, converted from API)
    """
    logger.info("Starting candidate transformation pipeline...")

    # 1. Ingest Raw Source Data (files or URLs)
    raw_ats = load_source(ats_input)
    raw_gh = load_source(github_input)

    # 2. Extract into Intermediate Shapes
    ats_profile = extract_ats(raw_ats) if raw_ats else {}
    gh_profile = extract_github(raw_gh) if raw_gh else {}

    # 3. Merge Records (Entity Resolution & Conflict Resolution)
    merged_profile = {}
    if ats_profile and gh_profile:
        if are_same_candidate(ats_profile, gh_profile):
            logger.info("Entity Resolution: ATS and GitHub profiles matched. Merging profiles...")
            merged_profile = merge_candidates(ats_profile, gh_profile)
        else:
            logger.warning("Entity Resolution: Profiles did not match. Merging anyway but flagging conflict.")
            merged_profile = merge_candidates(ats_profile, gh_profile)
            merged_profile["overall_confidence"] = 0.2
            merged_profile["provenance"].append({
                "field": "overall_profile",
                "source": "System",
                "method": "Failed entity resolution checks; candidate match unconfirmed."
            })
    elif ats_profile:
        logger.info("Ingesting candidate from ATS source only.")
        merged_profile = fill_single_source(ats_profile, "ATS")
    elif gh_profile:
        logger.info("Ingesting candidate from GitHub source only.")
        merged_profile = fill_single_source(gh_profile, "GitHub")
    else:
        logger.warning("No candidate source files could be extracted. Returning empty profile.")
        merged_profile = fill_single_source({}, "None")

    # 4. Apply Dynamic Custom Config (Projection Layer)
    projected_profile = project_profile(merged_profile, config)

    # 5. Schema Validation
    validate_projected(projected_profile, config)

    logger.info("Pipeline run successfully completed.")
    return projected_profile
