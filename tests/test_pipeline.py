import unittest
from src.normalizers import normalize_date, normalize_phone, normalize_country, canonicalize_skill
from src.extractors.ats_extractor import extract_ats
from src.extractors.github_extractor import extract_github
from src.merger import are_same_candidate, merge_candidates, string_similarity
from src.projector import project_profile
from src.validator import validate_projected

class TestCandidateTransformer(unittest.TestCase):

    def test_normalization(self):
        # 1. Date Normalization
        self.assertEqual(normalize_date("Jan 2026"), "2026-01")
        self.assertEqual(normalize_date("2026-01-15"), "2026-01")
        self.assertEqual(normalize_date("01/2026"), "2026-01")
        self.assertEqual(normalize_date("2026"), "2026-01")
        self.assertIsNone(normalize_date("Present"))
        self.assertIsNone(normalize_date("Current"))

        # 2. Phone Normalization
        self.assertEqual(normalize_phone("+1 (555) 019-2834"), "+15550192834")
        self.assertEqual(normalize_phone("555-019-2834"), "+15550192834")
        self.assertEqual(normalize_phone("+91-9876543210"), "+919876543210")

        # 3. Country Normalization
        self.assertEqual(normalize_country("United States"), "US")
        self.assertEqual(normalize_country("India"), "IN")
        self.assertEqual(normalize_country("IN"), "IN")
        self.assertIsNone(normalize_country("Atlantis"))

        # 4. Skill Canonicalization
        self.assertEqual(canonicalize_skill("python3"), "python")
        self.assertEqual(canonicalize_skill("ReactJS"), "react")
        self.assertEqual(canonicalize_skill("react.js"), "react")
        self.assertEqual(canonicalize_skill("GitHub"), "git")
        self.assertEqual(canonicalize_skill("data structures"), "algorithms")
        self.assertEqual(canonicalize_skill("Jupyter Notebook"), "jupyter")

    def test_entity_resolution(self):
        ats = {
            "full_name": "Sindu Patlolla",
            "emails": ["patlollasindu@gmail.com"],
            "phones": ["+15550192834"],
            "location": {"country": "IN"}
        }
        gh_same = {
            "full_name": "PATLOLLA SINDU", # reversed name
            "emails": ["patlollasindu@gmail.com"],
            "phones": ["+15550192834"],
            "location": {"country": "IN"}
        }
        gh_different = {
            "full_name": "Jane Doe",
            "emails": ["jane.doe@example.com"],
            "phones": ["+15559998888"],
            "location": {"country": "US"}
        }
        
        self.assertTrue(are_same_candidate(ats, gh_same))
        self.assertFalse(are_same_candidate(ats, gh_different))

    def test_conflict_resolution_and_provenance(self):
        ats = {
            "full_name": "Sindu Patlolla",
            "emails": ["patlollasindu@gmail.com"],
            "phones": ["+15550192834"],
            "location": {"city": "Hyderabad", "country": "IN"},
            "headline": "Developer",
            "years_experience": 2.5,
            "skills": ["python", "algorithms"]
        }
        gh = {
            "full_name": "Sindu Patlolla",
            "emails": ["patlollasindu@gmail.com"],
            "phones": ["+15550192834"],
            "location": {"city": "Hyderabad", "country": "IN"},
            "headline": "Lead Engineer", # Conflict with ATS (Developer)
            "years_experience": 3.0,     # Conflict with ATS (2.5)
            "skills": ["python", "react"]
        }

        merged = merge_candidates(ats, gh, second_source_name="GitHub")
        
        # 1. Headline priority is second source (Lead Engineer)
        self.assertEqual(merged["headline"], "Lead Engineer")
        # 2. Headline is in conflict, so confidence must be 0.4
        headline_provenance = [p for p in merged["provenance"] if p["field"] == "headline"][0]
        self.assertEqual(headline_provenance["source"], "GitHub")
        self.assertTrue("Conflict" in headline_provenance["method"])
        
        # 3. Overall confidence is decreased due to conflicts
        self.assertTrue(merged["overall_confidence"] < 1.0)
        
        # 4. Corroborated fields have 1.0 confidence (e.g. emails match exactly)
        email_provenance = [p for p in merged["provenance"] if p["field"] == "emails"][0]
        self.assertEqual(email_provenance["source"], "ATS & GitHub")
        self.assertTrue("Corroborated" in email_provenance["method"])

    def test_projection_layer(self):
        merged = {
            "full_name": "Sindu Patlolla",
            "emails": ["patlollasindu@gmail.com", "backup@sindu.com"],
            "phones": ["+15550192834"],
            "skills": [{"name": "python", "confidence": 1.0}],
            "headline": "Intern",
            "overall_confidence": 0.85,
            "provenance": [{"field": "full_name", "source": "ATS", "method": "Corroborated"}]
        }

        config = {
            "fields": [
                {"path": "name", "from": "full_name", "type": "string", "required": True},
                {"path": "primary_email", "from": "emails[0]", "type": "string"},
                {"path": "skills_list", "from": "skills[].name", "type": "string[]"}
            ],
            "include_confidence": True,
            "on_missing": "null"
        }

        projected = project_profile(merged, config)
        
        # Validate projection mappings
        self.assertEqual(projected["name"], "Sindu Patlolla")
        self.assertEqual(projected["primary_email"], "patlollasindu@gmail.com")
        self.assertEqual(projected["skills_list"], ["python"])
        self.assertEqual(projected["overall_confidence"], 0.85)

        # Validate that it passes validation check
        self.assertTrue(validate_projected(projected, config))

    def test_missing_required_validation(self):
        merged = {
            "emails": ["patlollasindu@gmail.com"]
        }
        config = {
            "fields": [
                {"path": "name", "from": "full_name", "type": "string", "required": True}
            ],
            "include_confidence": False,
            "on_missing": "error"
        }
        
        # Running projector with missing required and on_missing="error" should raise error
        with self.assertRaises(ValueError):
            project_profile(merged, config)

if __name__ == "__main__":
    unittest.main()
