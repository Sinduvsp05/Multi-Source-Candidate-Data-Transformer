import argparse
import json
import sys
import os
import logging
from src.pipeline import run_pipeline
from src.extractors.github_extractor import fetch_github_data

# Configure root logger
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("CLI")

def main():
    parser = argparse.ArgumentParser(
        description="Eightfold Multi-Source Candidate Data Transformer Pipeline CLI"
    )
    parser.add_argument(
        "--ats",
        required=True,
        help="Path or URL to the structured ATS JSON file"
    )
    parser.add_argument(
        "--github",
        required=False,
        help="Path or URL to the unstructured GitHub profile (optional, defaults to extracting from ATS)"
    )
    parser.add_argument(
        "--config",
        required=True,
        help="Path to the runtime projection config JSON file"
    )
    parser.add_argument(
        "--output",
        help="Path to save the transformed output JSON. If omitted, prints to stdout."
    )

    args = parser.parse_args()

    # Load configuration
    try:
        with open(args.config, "r", encoding="utf-8") as f:
            config = json.load(f)
    except Exception as e:
        logger.error(f"Failed to load config file: {e}")
        sys.exit(1)

    github_path = args.github

    # If --github is not provided or is a URL, run the automated workflow fetch
    if not github_path or github_path.startswith(("http://", "https://")):
        # Read ATS JSON file to extract GitHub URL
        try:
            with open(args.ats, "r", encoding="utf-8") as f:
                ats_data = json.load(f)
        except Exception as e:
            logger.error(f"Failed to read ATS input file {args.ats} for URL extraction: {e}")
            sys.exit(1)

        github_url = github_path
        if not github_url:
            personal_info = ats_data.get("personal_info", {})
            github_url = personal_info.get("github")
            if not github_url:
                social_links = personal_info.get("social_links", [])
                for link in social_links:
                    if "github.com" in link:
                        github_url = link
                        break

        if not github_url:
            logger.error("No GitHub source URL provided or found in ATS candidate profile.")
            sys.exit(1)

        logger.info(f"Using GitHub source URL: {github_url}")

        # Ensure local directories exist
        project_root = os.path.dirname(os.path.abspath(__file__))
        github_sample_dir = os.path.join(project_root, "github_sample_data")
        os.makedirs(github_sample_dir, exist_ok=True)

        # Fetch unstructured GitHub profile and convert to structured format
        logger.info(f"Fetching unstructured data from GitHub URL: {github_url}")
        github_structured_data = fetch_github_data(github_url)
        if not github_structured_data:
            logger.error("Failed to fetch or convert GitHub profile data.")
            sys.exit(1)

        # Save structured and raw API data
        github_sample_file = os.path.join(github_sample_dir, "github_sample.json")
        try:
            with open(github_sample_file, "w", encoding="utf-8") as f:
                json.dump(github_structured_data, f, indent=2)
            
            raw_data_file = os.path.join(github_sample_dir, "github_raw_api_data.json")
            with open(raw_data_file, "w", encoding="utf-8") as f:
                json.dump(github_structured_data.get("unstructured_raw", {}), f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save intermediate GitHub files: {e}")
            sys.exit(1)

        github_path = github_sample_file

    # Run pipeline
    try:
        output_profile = run_pipeline(args.ats, github_path, config)
        
        # Output results
        json_output = json.dumps(output_profile, indent=2)
        if args.output:
            out_dir = os.path.dirname(os.path.abspath(args.output))
            os.makedirs(out_dir, exist_ok=True)
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(json_output)
            logger.info(f"Saved transformed candidate profile to {args.output}")
        else:
            print("\n--- Pipeline Output Profile ---")
            print(json_output)
            
    except Exception as e:
        logger.error(f"Pipeline execution failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
