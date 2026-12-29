from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from services.analyzer import TECHNICAL_SKILLS, SOFT_SKILLS, find_skills_in_text


def match_resume_to_job(resume_text, job_text, resume_tech_skills, resume_soft_skills):
    """
    Compute TF-IDF cosine similarity between resume_text and job_text,
    and identify matched and missing skills.
    """
    # 1. TF-IDF + Cosine Similarity
    vectorizer = TfidfVectorizer(stop_words="english")
    try:
        tfidf_matrix = vectorizer.fit_transform([resume_text, job_text])
        similarity = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
    except ValueError:
        similarity = 0.0

    match_percentage = round(float(similarity) * 100, 2)

    # 2. Required skills extracted from job description
    req_tech = find_skills_in_text(job_text, TECHNICAL_SKILLS)
    req_soft = find_skills_in_text(job_text, SOFT_SKILLS)

    resume_all = set(resume_tech_skills) | set(resume_soft_skills)
    required_all = []
    for skill in req_tech + req_soft:
        if skill not in required_all:
            required_all.append(skill)

    matched_skills = [s for s in required_all if s in resume_all]
    missing_skills = [s for s in required_all if s not in resume_all]
    missing_tech_skills = [s for s in req_tech if s not in set(resume_tech_skills)]

    return {
        "match_percentage": match_percentage,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "missing_tech_skills": missing_tech_skills,
    }
