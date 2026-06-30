import os
import logging
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

class BaseExtractor:
    """
    Base class for candidate data extractors.
    Each extractor takes a file path and produces a list of candidates.
    Each candidate is represented as a list of raw, un-normalized field-value records with provenance metadata.
    """
    def __init__(self, file_path: str):
        self.file_path = file_path
        self.source_name = os.path.basename(file_path)

    def extract(self) -> List[List[Dict[str, Any]]]:
        """
        Extracts raw fields from the source file.
        Returns:
            List[List[Dict[str, Any]]]: A list of candidate extractions.
            Each candidate extraction is a list of field dictionaries:
            [
              {"field": "field_name", "value": val, "source": "source_filename", "method": "method_name"},
              ...
            ]
        """
        raise NotImplementedError("Subclasses must implement the extract method.")
