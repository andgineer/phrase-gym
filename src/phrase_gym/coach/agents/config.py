_DEFAULT_AGENT_API_KEY_VARS: dict[str, list[str]] = {
    "claude": ["ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"],
    "codex": ["OPENAI_API_KEY"],
    "gemini": ["ANTIGRAVITY_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY"],
}

# Pinned so card quality does not follow the model the learner last chose for everyday work.
# Antigravity's free tier serves only Gemini Flash; the effort is part of its model name.
ROUTE_MODELS = {
    "codex": ("gpt-6.1-sol", "medium"),
    "claude": ("claude-opus-5-5", "medium"),
    "gemini-free": ("gemini-3.8-flash-low", "low"),
}
CLAUDE_MODEL = "--model {} --effort {}".format(*ROUTE_MODELS["claude"])
CODEX_MODEL = "--model {} -c model_reasoning_effort={}".format(*ROUTE_MODELS["codex"])
GEMINI_MODEL = f"--model {ROUTE_MODELS['gemini-free'][0]}"
AGENT_LAUNCH_DELAY = {"gemini": 10.0}

# The runner appends the prompt after these paid-route templates, or a prompt-file task if too long.
_DEFAULT_CODEX_CMD = (
    "codex exec {model} --ephemeral --color never "
    "--output-schema {schema_file} --output-last-message {answer_file}"
)
_DEFAULT_CLAUDE_CMD = (
    "claude -p {model} --output-format json --json-schema {schema} --no-session-persistence --"
)
# news-recap's Antigravity template; the runner adds --log-file. -p must come last.
_DEFAULT_GEMINI_CMD = (
    "agy {model} --dangerously-skip-permissions --output-format json "
    '-p "Read your task from {prompt_file} and execute it."'
)

# Coach starts from this allowlist instead of the whole parent environment.
INHERITED_ENVIRONMENT = (
    "HOME",
    "USER",
    "LOGNAME",
    "PATH",
    "SHELL",
    "TMPDIR",
    "LANG",
    "LC_ALL",
    "LC_CTYPE",
    "SSL_CERT_FILE",
    "SSL_CERT_DIR",
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "NO_PROXY",
    "CODEX_HOME",
    "CLAUDE_CONFIG_DIR",
)
