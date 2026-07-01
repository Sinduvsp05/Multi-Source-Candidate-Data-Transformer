import logging
from src.normalizers import normalize_phone, canonicalize_skill

logger = logging.getLogger("Projector")

def resolve_path(profile: dict, path_query: str):
    """
    Resolves path queries like:
    - 'full_name'
    - 'emails[0]'
    - 'skills[].name'
    Returns the resolved value or None if path not found.
    """
    if not path_query or not profile:
        return None

    # Case 1: Array index access like 'emails[0]'
    if "[0]" in path_query:
        field = path_query.replace("[0]", "").strip()
        arr = profile.get(field)
        if isinstance(arr, list) and len(arr) > 0:
            return arr[0]
        return None

    # Case 2: Array attribute extraction like 'skills[].name'
    if "[].name" in path_query:
        field = path_query.replace("[].name", "").strip()
        arr = profile.get(field)
        if isinstance(arr, list):
            return [item.get("name") for item in arr if isinstance(item, dict) and "name" in item]
        return []

    # Case 3: Simple lookup
    return profile.get(path_query)

def project_profile(canonical_profile: dict, config: dict) -> dict:
    """
    Reshapes the canonical profile into the final format defined by the config.
    Handles field selection, remapping, type coercion, missing value policies, and metadata exclusion.
    """
    if not canonical_profile:
        return {}

    projected = {}
    fields_config = config.get("fields") or []
    on_missing = config.get("on_missing", "null")  # "null", "omit", "error"

    for field_spec in fields_config:
        target_path = field_spec.get("path")
        source_path = field_spec.get("from") or target_path
        field_type = field_spec.get("type", "string")
        required = field_spec.get("required", False)
        normalize_rule = field_spec.get("normalize")

        # Resolve raw value from canonical profile
        val = resolve_path(canonical_profile, source_path)

        # Apply specific normalization override if requested
        if val is not None:
            if normalize_rule == "E164" and isinstance(val, str):
                val = normalize_phone(val)
            elif normalize_rule == "canonical" and isinstance(val, str):
                val = canonicalize_skill(val)
            elif normalize_rule == "canonical" and isinstance(val, list):
                val = [canonicalize_skill(item) for item in val if isinstance(item, str)]

        # Check missing or null values
        if val is None or val == [] or val == {}:
            if required:
                if on_missing == "error":
                    raise ValueError(f"Required field '{target_path}' is missing or empty in canonical profile.")
                elif on_missing == "omit":
                    continue
                else: # "null"
                    projected[target_path] = None
            else:
                if on_missing == "omit":
                    continue
                else: # "null"
                    projected[target_path] = None
        else:
            # Perform basic type checks and coercion if needed
            if field_type == "string" and not isinstance(val, str):
                val = str(val)
            elif field_type == "number" and not isinstance(val, (int, float)):
                try:
                    val = float(val)
                except ValueError:
                    val = None
            elif field_type == "string[]" and not isinstance(val, list):
                val = [str(val)]
                
            projected[target_path] = val

    # Include confidence and provenance only if configured
    include_meta = config.get("include_confidence", True)
    if include_meta:
        if "overall_confidence" in canonical_profile:
            projected["overall_confidence"] = canonical_profile["overall_confidence"]
        if "provenance" in canonical_profile:
            projected["provenance"] = canonical_profile["provenance"]

    return projected
