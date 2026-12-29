import re

# Maintained list of common technical skills
TECHNICAL_SKILLS = [
    "python", "java", "c++", "c#", "c", "javascript", "typescript", "html", "css",
    "bootstrap", "tailwind", "react", "angular", "vue", "node.js", "express",
    "flask", "django", "fastapi", "spring boot", "php", "ruby", "go", "rust",
    "sql", "mysql", "postgresql", "sqlite", "mongodb", "oracle", "redis",
    "pandas", "numpy", "scikit-learn", "tensorflow", "pytorch", "keras",
    "machine learning", "deep learning", "nlp", "natural language processing",
    "data visualization", "matplotlib", "seaborn", "power bi", "tableau", "excel",
    "git", "github", "docker", "kubernetes", "linux", "aws", "azure", "gcp",
    "rest api", "graphql", "json", "xml", "unit testing", "pytest", "selenium",
    "oop", "data structures", "algorithms", "cybersecurity", "networking"
]

# Maintained list of common soft skills
SOFT_SKILLS = [
    "communication", "teamwork", "leadership", "problem solving",
    "analytical thinking", "time management", "adaptability", "creativity",
    "collaboration", "presentation", "critical thinking", "attention to detail",
    "project management", "decision making", "mentoring", "work ethic",
    "organization", "conflict resolution", "interpersonal skills"
]

# Section headings used to split resume text
SECTION_ALIASES = {
    "education": ["education", "academic background", "academics", "qualifications"],
    "experience": ["experience", "work experience", "employment", "internship", "internships", "career history"],
    "projects": ["projects", "academic projects", "personal projects", "key projects"],
    "certifications": ["certifications", "certificates", "licenses", "courses", "training"],
    "other": ["skills", "technical skills", "soft skills", "summary", "profile", "objective",
              "achievements", "awards", "languages", "interests", "hobbies", "references", "declaration"]
}


def find_skills_in_text(text, skill_list):
    """Find skills from skill_list present in text using boundary-safe matching."""
    lower_text = text.lower()
    found = []
    for skill in skill_list:
        pattern = r"(?<![\w+#])" + re.escape(skill.lower()) + r"(?![\w+#])"
        if re.search(pattern, lower_text):
            found.append(skill)
    return found


def extract_email(text):
    """Extract the first email address found in the text, or 'Not found'."""
    match = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)
    return match.group(0) if match else "Not found"


def extract_name(text):
    """Extract candidate name from the first few non-empty lines of the resume."""
    skip_words = {"resume", "curriculum vitae", "cv", "profile", "contact", "email", "phone", "address"}
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for line in lines[:6]:
        lower = line.lower()
        if "@" in line or "http" in lower or any(w == lower for w in skip_words):
            continue
        # Skip lines that are mostly digits/phone numbers
        digits = sum(ch.isdigit() for ch in line)
        if digits > 4:
            continue
        # Clean common prefixes
        cleaned = re.sub(r"^(name\s*[:\-]\s*)", "", line, flags=re.IGNORECASE).strip()
        if 2 <= len(cleaned) <= 60 and len(cleaned.split()) <= 5:
            return cleaned
    return "Not found"


def _match_heading(line):
    """Return canonical section name if line looks like a section heading, else None."""
    cleaned = re.sub(r"[:\-_|•]+", "", line).strip().lower()
    if len(cleaned) > 40 or not cleaned:
        return None
    for section, aliases in SECTION_ALIASES.items():
        if cleaned in aliases:
            return section
    return None


def extract_sections(text):
    """Collect lines under Education, Experience, Projects, and Certifications headings."""
    sections = {
        "education": [],
        "experience": [],
        "projects": [],
        "certifications": [],
    }
    current_section = None

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        heading = _match_heading(line)
        if heading is not None:
            current_section = heading if heading in sections else None
            continue
        if current_section in sections:
            sections[current_section].append(line)

    return {
        key: ("\n".join(lines) if lines else "Not found")
        for key, lines in sections.items()
    }


def analyze_resume(text):
    """Run M3 resume analysis and return extracted candidate details, skills, and sections."""
    name = extract_name(text)
    email = extract_email(text)
    technical_skills = find_skills_in_text(text, TECHNICAL_SKILLS)
    soft_skills = find_skills_in_text(text, SOFT_SKILLS)
    sections = extract_sections(text)

    return {
        "candidate_name": name,
        "candidate_email": email,
        "technical_skills": technical_skills,
        "soft_skills": soft_skills,
        "education_text": sections["education"],
        "experience_text": sections["experience"],
        "projects_text": sections["projects"],
        "certifications_text": sections["certifications"],
        "word_count": len(text.split()),
    }
