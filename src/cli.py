import argparse
import json
import os
import sys
import logging
import glob
from typing import List

from src.extractors.extract import extract_from_files
from src.normalize import normalize_all_extractions
from src.merge import merge_all_candidates
from src.confidence import score_all_candidates
from src.project import project_all_candidates
from src.validate import (
    validate_canonical_candidate,
    validate_config,
    validate_projected_candidate
)

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s", stream=sys.stderr)
logger = logging.getLogger(__name__)

def run_pipeline(inputs: List[str], config_path: str = None, out_path: str = None) -> int:
    """
    Executes the candidate ETL pipeline end-to-end.
    """
    try:
        logger.info("Initializing Multi-Source Candidate Data Transformer pipeline...")
        
        # Resolve glob input file patterns
        resolved_inputs = []
        for inp in inputs:
            # Handle standard glob expansions
            matched_files = glob.glob(inp)
            if matched_files:
                resolved_inputs.extend(matched_files)
            else:
                resolved_inputs.append(inp)
                
        # Remove duplicates and filter existing files
        resolved_inputs = list(set(resolved_inputs))
        valid_inputs = []
        for path in resolved_inputs:
            if os.path.exists(path):
                valid_inputs.append(path)
            else:
                logger.warning(f"Input path does not exist, skipping: {path}")
                
        if not valid_inputs:
            logger.error("No valid source files provided to the pipeline.")
            return 1
            
        # Stage 1 & 2: Detect & Extract
        raw_extractions = extract_from_files(valid_inputs)
        logger.info(f"Successfully extracted {len(raw_extractions)} candidate profile raw sets.")
        
        # Stage 3: Normalize
        normalized_extractions = normalize_all_extractions(raw_extractions)
        logger.info("Field-level normalization completed.")
        
        # Stage 4: Merge (Conflict Resolution)
        merged_candidates = merge_all_candidates(normalized_extractions)
        logger.info(f"Duplicate resolution complete. Found {len(merged_candidates)} unique candidates.")
        
        # Stage 5: Confidence Scoring
        scored_candidates = score_all_candidates(merged_candidates)
        logger.info("Confidence scoring completed.")
        
        # Validate canonical records
        for cand in scored_candidates:
            validate_canonical_candidate(cand)
        logger.info("All canonical candidate records validated successfully.")
            
        # Stage 6 & 7: Project & Validate
        config = None
        if config_path:
            logger.info(f"Loading projection configuration: {config_path}")
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            validate_config(config)
            
        projected = project_all_candidates(scored_candidates, config)
        
        if config:
            for cand in projected:
                validate_projected_candidate(cand, config)
            logger.info("All projected records validated against configuration schema.")
                
        # Format output
        output_json = json.dumps(projected, indent=2)
        
        # Output handling
        if out_path:
            logger.info(f"Saving final projected JSON to {out_path}")
            # Ensure parent directories exist
            os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
            with open(out_path, 'w', encoding='utf-8') as f:
                f.write(output_json)
        else:
            # Print output directly to stdout
            print(output_json)
            
        logger.info("ETL Pipeline execution completed successfully.")
        return 0
        
    except Exception as e:
        logger.error(f"ETL Pipeline execution failed: {e}", exc_info=True)
        return 1

def main():
    parser = argparse.ArgumentParser(description="Multi-Source Candidate Data Transformer CLI")
    parser.add_argument("--inputs", nargs="+", required=True, help="Input files or file patterns (glob)")
    parser.add_argument("--config", help="Path to runtime projection config JSON file")
    parser.add_argument("--out", help="Path to save output JSON. Prints to stdout if not specified.")
    
    args = parser.parse_args()
    sys.exit(run_pipeline(args.inputs, args.config, args.out))
