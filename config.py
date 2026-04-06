# ── commit-grader configuration ───────────────────────────────────────────────
# Edit these to match your setup.

# Ollama settings
OLLAMA_URL  = "http://localhost:11434/api/generate"
MODEL       = "phi3"          # any model you have pulled: mistral, phi3, etc.
TIMEOUT     = 60                # seconds before request gives up

# Grading behaviour
MIN_PASS_SCORE  = 6             # scores below this block the commit (hook mode)
WARN_SCORE      = 7             # scores below this show a warning but still pass

# History
HISTORY_FILE    = ".commit_grades.json"   # saved in current working directory
MAX_HISTORY     = 100                     # max entries kept in history file
