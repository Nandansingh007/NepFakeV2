# schema/validator.py
# =============================================================================
# Validation functions for NepFakeV2Example records.
# Called by the pipeline after normalization to catch bad records
# before they enter the dataset.
#
# Usage:
#   from schema.validator import validate_example, ValidationResult
# =============================================================================

from dataclasses import dataclass
from typing import List
from schema.schema import NepFakeV2Example, RawArticle
from config.settings import (LABELS, LABEL_SOURCES, LABELS_FINE, LABEL_FINE_TO_COARSE,
                             BENCHMARK_EXCLUDED_SOURCES, CLAIM_SOURCES, is_devanagari)

SPLITS = {"", "train", "dev", "test", "new"}
DATE_PRECISIONS = {"", "day", "month", "year"}
LANGUAGES = {"", "ne", "en"}


# =============================================================================
# VALIDATION RESULT
# =============================================================================

@dataclass
class ValidationResult:
    """
    Result of validating a single NepFakeV2Example.
    
    Attributes:
        is_valid:   True if record passes all checks
        errors:     List of hard failures — record must be fixed or dropped
        warnings:   List of soft issues — record is kept but flagged
        example_id: ID of the record being validated
    """
    is_valid: bool
    errors: List[str]
    warnings: List[str]
    example_id: str = ""

    def __str__(self):
        lines = [f"ValidationResult for {self.example_id}"]
        lines.append(f"  Valid: {self.is_valid}")
        if self.errors:
            lines.append(f"  Errors ({len(self.errors)}):")
            for e in self.errors:
                lines.append(f"    - {e}")
        if self.warnings:
            lines.append(f"  Warnings ({len(self.warnings)}):")
            for w in self.warnings:
                lines.append(f"    - {w}")
        return "\n".join(lines)


# =============================================================================
# EXAMPLE VALIDATOR
# =============================================================================

def validate_example(example: NepFakeV2Example) -> ValidationResult:
    """
    Validate a single NepFakeV2Example record.
    
    Hard errors → record is dropped from dataset
    Warnings    → record is kept but flagged in annotator_notes
    
    Args:
        example: NepFakeV2Example to validate
    
    Returns:
        ValidationResult with errors and warnings
    """
    errors = []
    warnings = []

    # --- example_id ---
    if not example.example_id:
        errors.append("example_id is empty")
    elif not example.example_id.startswith("NF2_"):
        errors.append(f"example_id format invalid: {example.example_id}")

    # --- claim_text ---
    if not example.claim_text or not example.claim_text.strip():
        errors.append("claim_text is empty")
    elif len(example.claim_text.strip()) < 10:
        errors.append(f"claim_text too short ({len(example.claim_text)} chars): {example.claim_text}")

    if example.claim_text and not is_devanagari(example.claim_text):
        warnings.append("claim_text contains no Devanagari script")

    # --- verdict_label ---
    # -1 (UNKNOWN) is a valid pipeline label but must not reach the dataset
    # exporter filters -1 records, validator enforces this as a hard error
    if example.verdict_label == -1:
        errors.append(
            "verdict_label is -1 (UNKNOWN) — unmappable verdict, "
            "record must not enter dataset"
        )
    elif example.verdict_label not in LABELS:
        errors.append(f"verdict_label invalid: {example.verdict_label} — must be one of {list(LABELS.keys())}")

    # --- verdict_label_text ---
    if not example.verdict_label_text:
        errors.append("verdict_label_text is empty")
    elif example.verdict_label_text not in LABELS.values():
        errors.append(f"verdict_label_text invalid: {example.verdict_label_text}")

    # --- label consistency ---
    if (example.verdict_label in LABELS and
        example.verdict_label_text and
        LABELS.get(example.verdict_label) != example.verdict_label_text):
        errors.append(
            f"label mismatch: verdict_label={example.verdict_label} "
            f"but verdict_label_text='{example.verdict_label_text}' "
            f"(expected '{LABELS.get(example.verdict_label)}')"
        )

    # --- evidence_text ---
    if not example.evidence_text or not example.evidence_text.strip():
        errors.append("evidence_text is empty")
    elif len(example.evidence_text.strip()) < 50:
        warnings.append(f"evidence_text very short ({len(example.evidence_text)} chars)")

    # --- source_name ---
    valid_sources = {"techpana", "nepalfactcheck"}
    if not example.source_name:
        errors.append("source_name is empty")
    elif example.source_name not in valid_sources:
        errors.append(f"source_name unknown: {example.source_name}")

    # --- source_type ---
    valid_source_types = {"fact_checker", "newspaper"}
    if not example.source_type:
        errors.append("source_type is empty")
    elif example.source_type not in valid_source_types:
        errors.append(f"source_type invalid: {example.source_type}")

    # --- source_url ---
    if not example.source_url:
        errors.append("source_url is empty")
    elif not example.source_url.startswith("http"):
        errors.append(f"source_url invalid: {example.source_url}")

    # --- date_published ---
    if not example.date_published:
        warnings.append("date_published is empty")
    else:
        import re
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", example.date_published):
            errors.append(f"date_published not ISO format: {example.date_published}")

    # --- label_basis ---
    valid_bases = {"fact_checker_verdict", "source_credibility"}
    if example.label_basis not in valid_bases:
        errors.append(f"label_basis invalid: {example.label_basis}")

    # --- label_basis consistency ---
    if example.source_type == "newspaper" and example.label_basis != "source_credibility":
        errors.append(
            f"newspaper source must have label_basis='source_credibility', "
            f"got '{example.label_basis}'"
        )

    if example.source_type == "fact_checker" and example.label_basis != "fact_checker_verdict":
        errors.append(
            f"fact_checker source must have label_basis='fact_checker_verdict', "
            f"got '{example.label_basis}'"
        )

    # --- label_source (schema 1.1) ---
    # Empty is allowed (records built by hand, or read from a 1.0 file);
    # anything else must be a known source.
    if example.label_source and example.label_source not in LABEL_SOURCES:
        errors.append(f"label_source invalid: {example.label_source}")
    elif not example.label_source:
        warnings.append("label_source is empty")

    # --- label_fine (schema 2.0) ---
    # Empty is allowed (hand-built records, older files) with a warning.
    # Otherwise it must be known and agree with the coarse label.
    if not example.label_fine:
        warnings.append("label_fine is empty")
    elif example.label_fine not in LABELS_FINE:
        errors.append(f"label_fine invalid: {example.label_fine}")
    elif LABEL_FINE_TO_COARSE[example.label_fine] != example.verdict_label:
        errors.append(
            f"label_fine {example.label_fine} does not match "
            f"verdict_label {example.verdict_label}")

    # --- in_main_benchmark consistency ---
    if example.in_main_benchmark:
        if example.label_fine not in ("FALSE", "MISLEADING"):
            errors.append(
                f"in_main_benchmark=True but label_fine is '{example.label_fine}' "
                f"(main task is FALSE vs MISLEADING)")
        if example.label_source in BENCHMARK_EXCLUDED_SOURCES:
            errors.append(
                f"in_main_benchmark=True but label_source is "
                f"'{example.label_source}' (excluded from the benchmark)")

    if example.in_main_benchmark and example.needs_review:
        errors.append(
            f"in_main_benchmark=True but needs_review ({example.review_reasons})")
    if bool(example.needs_review) != bool(example.review_reasons):
        errors.append("needs_review and review_reasons disagree")

    if example.in_main_benchmark and example.language and example.language != "ne":
        errors.append(
            f"in_main_benchmark=True but language is '{example.language}' "
            f"(the main benchmark is Nepali only)")

    # --- text provenance / language / dates (schema 2.0) ---
    if example.claim_source and example.claim_source not in CLAIM_SOURCES:
        errors.append(f"claim_source invalid: {example.claim_source}")
    if example.verified not in ("gold", "silver"):
        errors.append(f"verified invalid: {example.verified}")
    if (example.verified == "gold") != (example.label_source == "hand_checked"):
        errors.append("verified must be gold exactly when label_source is hand_checked")
    from pipeline.claim_extractor import PLATFORM_VALUES
    bad = [p for p in (example.claim_platform or "").split("|") if p and p not in PLATFORM_VALUES]
    if bad:
        errors.append(f"claim_platform invalid: {bad}")
    if example.language not in LANGUAGES:
        errors.append(f"language invalid: {example.language}")
    if example.language and example.is_native_nepali != (example.language == "ne"):
        errors.append("is_native_nepali does not match language")
    if example.date_precision not in DATE_PRECISIONS:
        errors.append(f"date_precision invalid: {example.date_precision}")
    if example.date_published and not example.date_precision:
        warnings.append("date_precision is empty")
    if (example.date_published and example.date_scraped
            and example.date_published > example.date_scraped):
        # A publication date after the scrape is a parsing error (brief N8)
        errors.append(
            f"date_published {example.date_published} is after "
            f"date_scraped {example.date_scraped}")
    if example.split not in SPLITS:
        errors.append(f"split invalid: {example.split}")
    if example.split_random not in SPLITS:
        errors.append(f"split_random invalid: {example.split_random}")

    # --- schema_version ---
    if not example.schema_version:
        errors.append("schema_version is empty")

    if not example.topic_category or example.topic_category == "other":
        warnings.append("topic_category is 'other' — may need manual review")

    return ValidationResult(
        is_valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
        example_id=example.example_id,
    )


# =============================================================================
# BATCH VALIDATOR
# =============================================================================

def validate_batch(examples: List[NepFakeV2Example]) -> dict:
    """
    Validate a list of NepFakeV2Example records.
    
    Args:
        examples: List of NepFakeV2Example to validate
    
    Returns:
        Dict with keys:
            valid:    list of valid NepFakeV2Example
            invalid:  list of (NepFakeV2Example, ValidationResult) tuples
            stats:    summary statistics
    """
    valid = []
    invalid = []

    for example in examples:
        result = validate_example(example)
        if result.is_valid:
            valid.append(example)
        else:
            invalid.append((example, result))

    stats = {
        "total":     len(examples),
        "valid":     len(valid),
        "invalid":   len(invalid),
        "pass_rate": f"{len(valid) / len(examples) * 100:.1f}%" if examples else "0%",
    }

    return {
        "valid":   valid,
        "invalid": invalid,
        "stats":   stats,
    }


# =============================================================================
# RAW ARTICLE VALIDATOR
# =============================================================================

def validate_raw_article(article: RawArticle) -> ValidationResult:
    """
    Validate a RawArticle before it enters normalization.
    Catches bad scrapes early — before normalization wastes time on them.
    
    Args:
        article: RawArticle to validate
    
    Returns:
        ValidationResult with errors and warnings
    """
    errors = []
    warnings = []

    if not article.source_url or not article.source_url.startswith("http"):
        errors.append(f"source_url invalid: {article.source_url}")

    if not article.title or not article.title.strip():
        errors.append("title is empty")

    if not article.body_text or not article.body_text.strip():
        errors.append("body_text is empty")
    elif len(article.body_text.strip()) < 100:
        warnings.append(f"body_text very short ({len(article.body_text)} chars)")

    if not article.date_scraped:
        errors.append("date_scraped is empty")

    if not article.source_name:
        errors.append("source_name is empty")

    return ValidationResult(
        is_valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
        example_id=article.source_url,
    )