import os

# Coach uses only the learner's subscription login: no CLI sees any vendor's API key or billing
# switch, nor the session variables of a Claude Code that started Coach.
STRIPPED_VARIABLES = frozenset(
    {
        "ANTHROPIC_API_KEY",
        "ANTHROPIC_AUTH_TOKEN",
        "OPENAI_API_KEY",
        "CODEX_API_KEY",
        "ANTIGRAVITY_API_KEY",
        "GEMINI_API_KEY",
        "GOOGLE_API_KEY",
        "GOOGLE_APPLICATION_CREDENTIALS",
        "GOOGLE_GENAI_USE_VERTEXAI",
        "CLAUDECODE",
        "CLAUDE_PID",
        "CLAUDE_EFFORT",
    },
)
# Includes the CLAUDE_CODE_USE_BEDROCK, _VERTEX and _FOUNDRY billing switches.
STRIPPED_PREFIXES = ("CLAUDE_CODE_",)
# A subscription login from `claude setup-token`, not an API key, so it stays.
KEPT_VARIABLES = frozenset({"CLAUDE_CODE_OAUTH_TOKEN"})


def agent_env() -> dict[str, str]:
    """news-recap's environment: the learner's own, minus keys, billing switches and sessions."""
    return {
        name: value
        for name, value in os.environ.items()
        if name in KEPT_VARIABLES
        or (name not in STRIPPED_VARIABLES and not name.startswith(STRIPPED_PREFIXES))
    }


# Pinned so card quality does not follow the model the learner last chose for everyday work.
# Antigravity puts the effort in the model ID and may retire it; see antigravity.py's fallback.
ROUTE_MODELS = {
    "codex": ("gpt-6.1-sol", "medium"),
    "claude": ("claude-opus-5-5", "medium"),
    "gemini-free": ("gemini-4-hydrogen-low", "low"),
}
CLAUDE_MODEL = "--model {} --effort {}".format(*ROUTE_MODELS["claude"])
CODEX_MODEL = "--model {} -c model_reasoning_effort={}".format(*ROUTE_MODELS["codex"])
GEMINI_MODEL = f"--model {ROUTE_MODELS['gemini-free'][0]}"
AGENT_LAUNCH_DELAY = {"gemini": 10.0}

# The runner appends the prompt after these paid-route templates, or a prompt-file task if too long.
# Cards need no tools beyond reading that file, so the CLIs skip the tool, plugin and server
# descriptions they would otherwise send with every call; Codex ignores unknown feature names.
_DEFAULT_CODEX_CMD = (
    "codex exec {model} --ephemeral --color never -c project_doc_max_bytes=0 "
    "-c features.plugins=false -c features.apps=false -c features.image_generation=false "
    "-c features.goals=false -c features.tool_suggest=false "
    "--output-schema {schema_file} --output-last-message {answer_file}"
)
# Dropped when the temporary folder lies in the home folder (Windows): it would block the task.
CLAUDE_HOME_DENY = '"Read(~/**)" '
_DEFAULT_CLAUDE_CMD = (
    "claude -p {model} --output-format json --json-schema {schema} --no-session-persistence "
    '--tools Read --allowed-tools "Read(/{read_folder}/**)" '
    f'--disallowed-tools {CLAUDE_HOME_DENY}"Read(//**/.env)" "Read(//**/.env.*)" '
    "--permission-mode manual --permission-prompts none --strict-mcp-config "
    "--setting-sources user --"
)
# news-recap's Antigravity template with AI-credit overage off; the runner adds --log-file.
# The settings JSON uses double quotes so Windows parses it too. -p must come last.
_DEFAULT_GEMINI_CMD = (
    "agy {model} --dangerously-skip-permissions --output-format json "
    '--settings "{{\\"useG1Credits\\":false}}" '
    '-p "Read your task from {prompt_file} and execute it."'
)
