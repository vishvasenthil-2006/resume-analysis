def _count_non_empty_lines(section_text):
    """Return number of meaningful lines in a section, or 0 if Not found."""
    if not section_text or section_text == "Not found":
        return 0
    return len([line for line in section_text.splitlines() if line.strip()])


def calculate_resume_score(analysis_data, match_percentage):
    """
    Calculate resume score out of 100 based on SRS rules:
    - Skills: 3 marks per technical skill + 2 per soft skill (max 30)
    - Education: 15 if education section has content, else 0
    - Experience: 5 marks per line of experience section (max 20)
    - Projects: 5 marks per line of projects section (max 15)
    - Job relevance: match percentage divided by 5, rounded (max 20)
    """
    tech_count = len(analysis_data.get("technical_skills", []))
    soft_count = len(analysis_data.get("soft_skills", []))
    skills_score = min(30, (3 * tech_count) + (2 * soft_count))

    edu_lines = _count_non_empty_lines(analysis_data.get("education_text", "Not found"))
    education_score = 15 if edu_lines > 0 else 0

    exp_lines = _count_non_empty_lines(analysis_data.get("experience_text", "Not found"))
    experience_score = min(20, 5 * exp_lines)

    proj_lines = _count_non_empty_lines(analysis_data.get("projects_text", "Not found"))
    projects_score = min(15, 5 * proj_lines)

    relevance_score = min(20, max(0, round(float(match_percentage) / 5.0)))

    total_score = (
        skills_score
        + education_score
        + experience_score
        + projects_score
        + relevance_score
    )

    return {
        "skills_score": skills_score,
        "education_score": education_score,
        "experience_score": experience_score,
        "projects_score": projects_score,
        "relevance_score": relevance_score,
        "total_score": total_score,
    }
