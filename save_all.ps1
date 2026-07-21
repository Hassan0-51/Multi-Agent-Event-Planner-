# Run this script to initialize git and commit all saved project files.
Set-Location $PSScriptRoot

if (-not (Test-Path .git)) {
    git init
    Write-Host "Git repository initialized."
}

git add .
git status --short

$msg = @"
Rebuild multi-agent meeting planner orchestration.

- Replace fixed 6-agent flow with 12-agent supervisor pipeline
- Add structured state, validation, memory, approval, and execution stages
- Support document upload summary/attachment and separate email recipients
- Fix Gemini model fallback and participant extraction
- Update FastAPI routes and Streamlit UI for approval workflow
"@

git commit -m $msg
Write-Host "Done. Commit created."
