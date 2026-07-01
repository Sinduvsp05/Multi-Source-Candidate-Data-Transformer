import logging

logger = logging.getLogger("Validator")

def validate_projected(projected: dict, config: dict) -> bool:
    """
    Validates that the projected output profile matches structural and type invariants.
    Raises ValueError on invalid constraints, returns True if valid.
    """
    if not projected:
        logger.warning("Validation skipped: profile is empty.")
        return True

    fields_config = config.get("fields") or []
    
    for field_spec in fields_config:
        path = field_spec.get("path")
        field_type = field_spec.get("type", "string")
        required = field_spec.get("required", False)

        # Check for presence of required field
        if path not in projected or projected[path] is None:
            if required:
                raise ValueError(f"Validation Error: Required field '{path}' is missing or null.")
            continue

        val = projected[path]

        # Check types
        if field_type == "string":
            if not isinstance(val, str):
                raise TypeError(f"Validation Error: Field '{path}' must be of type string, got {type(val).__name__}.")
        elif field_type == "number":
            if not isinstance(val, (int, float)):
                raise TypeError(f"Validation Error: Field '{path}' must be of type number, got {type(val).__name__}.")
        elif field_type == "string[]":
            if not isinstance(val, list):
                raise TypeError(f"Validation Error: Field '{path}' must be a list, got {type(val).__name__}.")
            for idx, item in enumerate(val):
                if not isinstance(item, str):
                    raise TypeError(f"Validation Error: Element {idx} in field '{path}' must be a string, got {type(item).__name__}.")
        elif field_type == "object":
            if not isinstance(val, dict):
                raise TypeError(f"Validation Error: Field '{path}' must be a dictionary, got {type(val).__name__}.")
        elif field_type == "object[]":
            if not isinstance(val, list):
                raise TypeError(f"Validation Error: Field '{path}' must be a list of objects, got {type(val).__name__}.")
            for idx, item in enumerate(val):
                if not isinstance(item, dict):
                    raise TypeError(f"Validation Error: Element {idx} in field '{path}' must be a dictionary, got {type(item).__name__}.")

    logger.info("Validation successful: Projected profile matches configuration schema.")
    return True
