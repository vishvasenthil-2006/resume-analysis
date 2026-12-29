import re


def generate_suggestions(resume_text, analysis_data, match_data):
    """
    Generate rule-based resume improvement suggestions (M6) matching SRS rules.
    """
    suggestions = []
    missing_tech = match_data.get("missing_tech_skills", [])
    missing_all = match_data.get("missing_skills", [])

    # 1. Missing technical skills -> list them and name up to 3 to improve first
    if missing_tech:
        top_three = ", ".join(missing_tech[:3])
        suggestions.append(
            f"Missing technical skills detected ({len(missing_tech)}): {', '.join(missing_tech)}. "
            f"Focus on learning or highlighting these top skills first: {top_three}."
        )
        # 2. Recommend a project using up to 2 of the missing technical skills
        project_skills = " and ".join(missing_tech[:2])
        suggestions.append(
            f"Project idea: Build and document a small hands-on project using {project_skills} "
            f"to demonstrate practical experience for this role."
        )

    # 3. Missing keywords -> remind user to include only if true for them
    if missing_all:
        keywords = ", ".join(missing_all[:6])
        suggestions.append(
            f"Important job keywords not found in your resume: {keywords}. "
            f"Add these keywords to your skills or project descriptions, only if you genuinely have experience with them."
        )

    # 4. Missing main sections
    missing_sections = []
    for key, label in [
        ("education_text", "Education"),
        ("experience_text", "Experience"),
        ("projects_text", "Projects"),
        ("certifications_text", "Certifications"),
    ]:
        if analysis_data.get(key, "Not found") == "Not found":
            missing_sections.append(label)

    if missing_sections:
        suggestions.append(
            f"Missing or unrecognized section(s): {', '.join(missing_sections)}. "
            f"Add clearly titled headings (for example, '{missing_sections[0]}') so automated parsers can read them."
        )

    # 5 & 6. Word count checks (< 150 or > 900)
    word_count = analysis_data.get("word_count", 0)
    if word_count < 150:
        suggestions.append(
            f"Your resume has only {word_count} words. Add more detail about your projects, "
            f"coursework, responsibilities, and tools used."
        )
    elif word_count > 900:
        suggestions.append(
            f"Your resume is {word_count} words long. Consider shortening it to 1–2 concise pages "
            f"focused on the most relevant skills and achievements."
        )

    # 7. Measurable results check (numbers, percentages, counts)
    has_metrics = bool(re.search(r"\b\d+%|\b\d+\+|\b\d+\s*(users|students|projects|hours|days|months|years|records|pages)\b", resume_text, re.IGNORECASE))
    if not has_metrics:
        suggestions.append(
            "No measurable results were detected. Add concrete figures where possible "
            "(for example, 'Improved query speed by 30%' or 'Built 3 full-stack modules')."
        )

    # 8. Always include formatting best practice
    suggestions.append(
        "Formatting tip: Use simple standard headings, concise bullet points, and a clean single-column layout "
        "so both recruiters and applicant tracking systems can scan your resume easily."
    )

    return suggestions
