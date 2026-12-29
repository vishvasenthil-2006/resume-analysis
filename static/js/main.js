document.addEventListener("DOMContentLoaded", function () {
    // 1. Auto-fill job description textarea when a stored job is chosen
    const jobSelect = document.getElementById("job_id");
    const jobTextarea = document.getElementById("job_text");
    if (jobSelect && jobTextarea) {
        jobSelect.addEventListener("change", function () {
            const selectedOption = jobSelect.options[jobSelect.selectedIndex];
            const desc = selectedOption.getAttribute("data-description") || "";
            if (desc) {
                jobTextarea.value = desc;
            }
        });
    }

    // 2. Client-side file validation (PDF/DOCX, max 5 MB)
    const fileInput = document.getElementById("resume_file");
    if (fileInput) {
        fileInput.addEventListener("change", function () {
            const file = fileInput.files[0];
            if (!file) return;
            const ext = file.name.split(".").pop().toLowerCase();
            if (ext !== "pdf" && ext !== "docx") {
                alert("Only .pdf and .docx files are allowed.");
                fileInput.value = "";
                return;
            }
            if (file.size > 5 * 1024 * 1024) {
                alert("File size exceeds the 5 MB limit.");
                fileInput.value = "";
            }
        });
    }

    // 3. History comparison form: require exactly 2 checkboxes
    const compareForm = document.getElementById("compareForm");
    if (compareForm) {
        compareForm.addEventListener("submit", function (e) {
            const checked = compareForm.querySelectorAll('input[name="analysis_ids"]:checked');
            if (checked.length !== 2) {
                e.preventDefault();
                alert("Please select exactly two analyses to compare.");
            }
        });
    }
});
