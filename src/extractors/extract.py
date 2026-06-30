import logging
from typing import List, Dict, Any
from src.detect import detect_source_type
from src.extractors.csv_extractor import RecruiterCSVExtractor
from src.extractors.ats_extractor import ATSJSONExtractor
from src.extractors.github_extractor import GitHubURLExtractor
from src.extractors.linkedin_extractor import LinkedInJSONExtractor
from src.extractors.resume_extractor import ResumeExtractor
from src.extractors.notes_extractor import RecruiterNotesExtractor

logger = logging.getLogger(__name__)

# Map source types to their corresponding extractor classes
EXTRACTOR_MAP = {
    "recruiter_csv": RecruiterCSVExtractor,
    "ats_json": ATSJSONExtractor,
    "github_url": GitHubURLExtractor,
    "linkedin_json": LinkedInJSONExtractor,
    "resume": ResumeExtractor,
    "recruiter_notes": RecruiterNotesExtractor
}

def extract_from_file(file_path: str) -> List[List[Dict[str, Any]]]:
    """
    Detects source type, instantiates the appropriate extractor, and parses candidate data.
    Ensures that any parser error is caught and does not crash the pipeline.
    """
    candidates = []
    try:
        source_type = detect_source_type(file_path)
        if source_type == 'unknown' or source_type not in EXTRACTOR_MAP:
            logger.warning(f"Skipping file {file_path}: Unknown or unsupported source type '{source_type}'")
            return candidates
            
        extractor_class = EXTRACTOR_MAP[source_type]
        logger.info(f"Extracting {file_path} using {extractor_class.__name__} ({source_type})")
        extractor = extractor_class(file_path)
        candidates = extractor.extract()
    except Exception as e:
        logger.warning(f"Failed to process file {file_path}: {e}")
        
    return candidates

def extract_from_files(file_paths: List[str]) -> List[List[Dict[str, Any]]]:
    """
    Extracts all candidate profiles from the provided list of files.
    """
    all_extractions = []
    for fp in file_paths:
        extractions = extract_from_file(fp)
        all_extractions.extend(extractions)
    return all_extractions
