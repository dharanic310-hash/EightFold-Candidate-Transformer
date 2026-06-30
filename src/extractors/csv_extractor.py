import csv
import logging
from typing import List, Dict, Any
from src.extractors.base import BaseExtractor

logger = logging.getLogger(__name__)

class RecruiterCSVExtractor(BaseExtractor):
    """
    Extracts candidate records from a recruiter-exported CSV.
    Expected columns: name, email, phone, current_company, title.
    """
    def extract(self) -> List[List[Dict[str, Any]]]:
        candidates = []
        try:
            with open(self.file_path, mode='r', encoding='utf-8-sig') as f:
                reader = csv.DictReader(f)
                if not reader.fieldnames:
                    logger.warning(f"CSV file {self.file_path} is empty or has no headers.")
                    return candidates
                
                # Check for expected headers and warn if any are missing
                expected_headers = {'name', 'email', 'phone', 'current_company', 'title'}
                missing_headers = expected_headers - set(reader.fieldnames)
                if missing_headers:
                    logger.warning(f"CSV file {self.file_path} is missing expected columns: {missing_headers}")

                for idx, row in enumerate(reader):
                    candidate_fields = []
                    for col in ['name', 'email', 'phone', 'current_company', 'title']:
                        val = row.get(col)
                        if val is not None and str(val).strip() != '':
                            candidate_fields.append({
                                "field": col,
                                "value": str(val).strip(),
                                "source": self.source_name,
                                "method": "csv_row_column_read"
                            })
                    if candidate_fields:
                        candidates.append(candidate_fields)
        except Exception as e:
            logger.warning(f"Failed to extract candidate data from CSV file {self.file_path}: {e}")
            
        return candidates
