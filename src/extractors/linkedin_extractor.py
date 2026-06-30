import json
import logging
from typing import List, Dict, Any
from src.extractors.base import BaseExtractor

logger = logging.getLogger(__name__)

class LinkedInJSONExtractor(BaseExtractor):
    """
    Extracts candidate records from a LinkedIn Profile JSON export.
    Typically contains fields like name, headline, experience, education.
    """
    def extract(self) -> List[List[Dict[str, Any]]]:
        candidates = []
        try:
            with open(self.file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            if not isinstance(data, dict):
                logger.warning(f"LinkedIn JSON file {self.file_path} does not represent a dictionary.")
                return candidates
                
            candidate_fields = []
            
            if 'name' in data and data['name']:
                candidate_fields.append({"field": "name", "value": str(data["name"]).strip(), "source": self.source_name, "method": "linkedin_field_read"})
            if 'headline' in data and data['headline']:
                candidate_fields.append({"field": "headline", "value": str(data["headline"]).strip(), "source": self.source_name, "method": "linkedin_field_read"})
            if 'experience' in data and isinstance(data["experience"], list):
                candidate_fields.append({"field": "experience", "value": data["experience"], "source": self.source_name, "method": "linkedin_field_read"})
            if 'education' in data and isinstance(data["education"], list):
                candidate_fields.append({"field": "education", "value": data["education"], "source": self.source_name, "method": "linkedin_field_read"})
                
            # Check for other potential standard fields
            if 'emails' in data:
                candidate_fields.append({"field": "emails", "value": data["emails"], "source": self.source_name, "method": "linkedin_field_read"})
            if 'phones' in data:
                candidate_fields.append({"field": "phones", "value": data["phones"], "source": self.source_name, "method": "linkedin_field_read"})
            if 'links' in data:
                candidate_fields.append({"field": "links", "value": data["links"], "source": self.source_name, "method": "linkedin_field_read"})
                
            if candidate_fields:
                candidates.append(candidate_fields)
        except Exception as e:
            logger.warning(f"Failed to extract candidate data from LinkedIn JSON file {self.file_path}: {e}")
            
        return candidates
