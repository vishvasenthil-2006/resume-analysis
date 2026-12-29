-- AI Resume Analysis and Job Matching System
-- MySQL Database Schema (6 tables + sample job descriptions)

CREATE DATABASE IF NOT EXISTS resume_analysis_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE resume_analysis_db;

-- 1. Users table (students/job seekers and admins)
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    email VARCHAR(180) NOT NULL UNIQUE,
    phone VARCHAR(30) DEFAULT '',
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('user', 'admin') NOT NULL DEFAULT 'user',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Uploaded resumes table
CREATE TABLE IF NOT EXISTS resumes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    original_filename VARCHAR(255) NOT NULL,
    stored_filename VARCHAR(255) NOT NULL,
    file_type VARCHAR(10) NOT NULL,
    extracted_text LONGTEXT NOT NULL,
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- 3. Job descriptions table (managed by admin)
CREATE TABLE IF NOT EXISTS job_descriptions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(180) NOT NULL,
    company VARCHAR(150) DEFAULT '',
    description TEXT NOT NULL,
    required_skills TEXT DEFAULT '',
    created_by INT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
);

-- 4. Resume analysis results table
CREATE TABLE IF NOT EXISTS resume_analysis (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    resume_id INT NOT NULL,
    job_id INT NULL,
    job_title VARCHAR(180) NOT NULL,
    job_text TEXT NOT NULL,
    candidate_name VARCHAR(150) NOT NULL,
    candidate_email VARCHAR(180) NOT NULL,
    technical_skills TEXT NOT NULL,
    soft_skills TEXT NOT NULL,
    education_text TEXT NOT NULL,
    experience_text TEXT NOT NULL,
    projects_text TEXT NOT NULL,
    certifications_text TEXT NOT NULL,
    skills_score INT NOT NULL DEFAULT 0,
    education_score INT NOT NULL DEFAULT 0,
    experience_score INT NOT NULL DEFAULT 0,
    projects_score INT NOT NULL DEFAULT 0,
    relevance_score INT NOT NULL DEFAULT 0,
    total_score INT NOT NULL DEFAULT 0,
    match_percentage DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    suggestions TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (resume_id) REFERENCES resumes(id) ON DELETE CASCADE,
    FOREIGN KEY (job_id) REFERENCES job_descriptions(id) ON DELETE SET NULL
);

-- 5. Matched and missing skills per analysis
CREATE TABLE IF NOT EXISTS matched_skills (
    id INT AUTO_INCREMENT PRIMARY KEY,
    analysis_id INT NOT NULL,
    skill_name VARCHAR(100) NOT NULL,
    status ENUM('matched', 'missing') NOT NULL,
    FOREIGN KEY (analysis_id) REFERENCES resume_analysis(id) ON DELETE CASCADE
);

-- 6. Analysis history summary table
CREATE TABLE IF NOT EXISTS analysis_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    analysis_id INT NOT NULL,
    resume_name VARCHAR(255) NOT NULL,
    job_title VARCHAR(180) NOT NULL,
    total_score INT NOT NULL,
    match_percentage DECIMAL(5,2) NOT NULL,
    analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (analysis_id) REFERENCES resume_analysis(id) ON DELETE CASCADE
);

-- Sample Job Descriptions
INSERT INTO job_descriptions (title, company, description, required_skills) VALUES
(
    'Python Flask Backend Developer',
    'TechNova Solutions',
    'We are looking for a junior Python Backend Developer to build and maintain web applications using Python, Flask, MySQL, and REST APIs. The candidate should understand HTML, CSS, JavaScript, SQL queries, Git, and unit testing. Good communication, teamwork, and problem solving skills are required.',
    'python, flask, mysql, sql, rest api, html, css, javascript, git, communication, teamwork, problem solving'
),
(
    'Data Analyst Intern',
    'InsightMetrics Pvt Ltd',
    'Seeking a Data Analyst Intern with strong skills in Python, SQL, Pandas, NumPy, Excel, and data visualization. Familiarity with scikit-learn, machine learning basics, and statistical analysis is a plus. Must have analytical thinking, attention to detail, and presentation skills.',
    'python, sql, pandas, numpy, excel, scikit-learn, machine learning, data visualization, communication, analytical thinking'
),
(
    'Frontend Web Developer',
    'PixelCraft Studio',
    'Looking for a Frontend Web Developer proficient in HTML, CSS, JavaScript, Bootstrap, and React. Experience with responsive design, Git, and consuming REST APIs is expected. Strong creativity, time management, and collaboration skills are valued.',
    'html, css, javascript, bootstrap, react, git, rest api, teamwork, time management, communication'
);
