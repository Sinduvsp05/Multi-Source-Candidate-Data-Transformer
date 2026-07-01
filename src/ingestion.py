import json
import os
import urllib.request
import urllib.error
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("Ingestion")

def load_source(source_path_or_url: str) -> dict:
    """
    Loads JSON source data from either a local file path or a public HTTP/HTTPS URL.
    Gracefully degrades on network error, malformed JSON, or missing files.
    """
    if not source_path_or_url:
        logger.warning("Empty source path or URL provided.")
        return {}

    # Case 1: Ingest from HTTP/HTTPS URL
    if source_path_or_url.startswith(("http://", "https://")):
        logger.info(f"Fetching remote source from URL: {source_path_or_url}")
        req = urllib.request.Request(
            source_path_or_url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as response:
                raw_data = response.read().decode("utf-8")
                return json.loads(raw_data)
        except urllib.error.URLError as e:
            logger.warning(f"URL connection error for {source_path_or_url}: {e}. Attempting local fallback.")
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse JSON response from URL: {e}. Attempting local fallback.")
        except Exception as e:
            logger.warning(f"Unexpected error fetching URL {source_path_or_url}: {e}. Attempting local fallback.")
        
        # Graceful fallback: Check if a local fallback file exists for GitHub or ATS data
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        
        fallback_names = []
        if "github" in source_path_or_url.lower():
            fallback_names.extend(["github_sample.json", "github_raw_api_data.json"])
        else:
            fallback_names.append("ats_sample.json")
            
        fallback_paths = []
        for name in fallback_names:
            fallback_paths.append(os.path.join(project_root, "github_sample_data", name))
            fallback_paths.append(os.path.join(project_root, "sample_data", name))
            
        for path in fallback_paths:
            if os.path.exists(path):
                logger.info(f"Fallback: Reading local sample file: {path}")
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        return json.load(f)
                except Exception as ex:
                    logger.error(f"Failed to load local fallback file {path}: {ex}")
        return {}

    # Case 2: Ingest from local file system
    else:
        logger.info(f"Loading local source from path: {source_path_or_url}")
        if not os.path.exists(source_path_or_url):
            logger.warning(f"Local file does not exist: {source_path_or_url}")
            return {}
        try:
            with open(source_path_or_url, "r", encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError as e:
            logger.error(f"Malformed JSON in local file {source_path_or_url}: {e}")
            return {}
        except Exception as e:
            logger.error(f"Error reading local file {source_path_or_url}: {e}")
            return {}
