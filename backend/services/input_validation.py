from backend.utils.text_cleaning import clean_job_description

MIN_DESCRIPTION_LENGTH = 40
MIN_RESUME_LENGTH = 80


def validate_job_description(text: str) -> str:
    cleaned = clean_job_description(text)
    if not cleaned:
        raise ValueError("Job description is required. Paste a job posting before analyzing.")
    if len(cleaned) < MIN_DESCRIPTION_LENGTH:
        raise ValueError("Job description must be at least 40 characters so the analysis has enough context.")
    return cleaned


def validate_resume_text(text: str) -> str:
    cleaned = clean_job_description(text)
    if not cleaned:
        raise ValueError("Resume text is required. Paste resume content before analyzing a match.")
    if len(cleaned) < MIN_RESUME_LENGTH:
        raise ValueError("Resume text must be at least 80 characters so the match analysis has enough context.")
    return cleaned
