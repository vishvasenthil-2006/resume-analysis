# AI Resume Analysis and Job Matching System

A college mini project built with **Python Flask**, **MySQL**, **Bootstrap 5**, **pdfplumber**, **python-docx**, and **scikit-learn**.

## Folder Structure

```text
resume-analysis/
├── app.py                  # Main Flask application and all web routes
├── config.py               # App configuration (MySQL, upload folder, 5 MB limit)
├── db.py                   # MySQL connection and parameterized query helpers
├── create_admin.py         # CLI script to create an administrator account
├── requirements.txt        # Python package dependencies
├── schema.sql              # MySQL database, 6 tables, and sample job descriptions
├── README.md               # Setup guide and module explanations
├── sample_data/            # Sample PDF/DOCX resumes and job descriptions
├── services/
│   ├── extractor.py        # Module 2: File validation & PDF/DOCX text extraction
│   ├── analyzer.py         # Module 3: Name, email, skills & section extraction
│   ├── scorer.py           # Module 4: 100-point resume scoring rubric
│   ├── matcher.py          # Module 5: TF-IDF + cosine similarity job matching
│   └── suggestions.py      # Module 6: Rule-based improvement suggestions
├── static/
│   ├── css/style.css       # Custom styling complementing Bootstrap 5
│   └── js/main.js          # Job auto-fill, file validation, compare check
├── templates/              # Bootstrap 5 Jinja2 HTML pages
└── uploads/                # Uploaded resumes stored with random UUID names
```

## Installation Steps

1. **Install Python 3.10+ and MySQL 8 (or MariaDB).**
2. **Create a virtual environment and install dependencies:**
   ```bash
   python -m venv venv
   source venv/bin/activate        # On Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. **Create the MySQL database and tables:**
   ```bash
   mysql -u root -p < schema.sql
   ```
4. **Configure database credentials (optional environment variables):**
   ```bash
   export MYSQL_HOST=localhost
   export MYSQL_USER=root
   export MYSQL_PASSWORD=your_password
   export MYSQL_DB=resume_analysis_db
   export SECRET_KEY=your-secret-key
   ```
5. **Create an admin account:**
   ```bash
   python create_admin.py
   ```
6. **Run the application:**
   ```bash
   python app.py
   ```
   Open `http://127.0.0.1:5000` in your browser.

## Simple Explanation of Each Module (For Viva)

1. **Module 1 – Users (`app.py`, `db.py`):** Handles user registration, login, logout, and profile updates. Passwords are hashed using `werkzeug.security` (`generate_password_hash` / `check_password_hash`), and sessions keep each user's data private.
2. **Module 2 – Resume Upload (`services/extractor.py`):** Accepts only `.pdf` and `.docx` files up to 5 MB, saves each file with a random UUID filename, extracts text using `pdfplumber` (PDF) or `python-docx` (DOCX paragraphs and tables), and rejects unreadable or image-only files.
3. **Module 3 – Resume Analysis (`services/analyzer.py`):** Uses regular expressions and keyword matching to extract candidate name, email, technical skills, soft skills, and sections (Education, Experience, Projects, Certifications). Missing fields display `"Not found"`.
4. **Module 4 – Resume Scoring (`services/scorer.py`):** Scores the resume out of 100 across five parts: Skills (30), Education (15), Experience (20), Projects (15), and Job Relevance (20).
5. **Module 5 – Job Matching (`services/matcher.py`):** Uses `TfidfVectorizer` and `cosine_similarity` from `scikit-learn` to measure how closely the resume text matches the job description, and lists matched and missing skills.
6. **Module 6 – Suggestions (`services/suggestions.py`):** Applies simple rule-based checks (missing skills, project ideas, missing sections, word count, measurable results, and formatting) to give actionable feedback.
7. **Module 7 – Admin (`app.py`, `create_admin.py`):** Allows administrators to view system counts, monitor users (without password hashes), download uploaded resumes, view analysis results, and add, edit, or delete job descriptions.
8. **Module 8 – History (`app.py`):** Saves every analysis in MySQL, lets users view past results newest-first, compare any two results side by side, and download a `.txt` report.
