import pytest

# Every variable that could bill an API account or tie a CLI to a calling Claude Code session.
FORBIDDEN = (
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_AUTH_TOKEN",
    "OPENAI_API_KEY",
    "CODEX_API_KEY",
    "ANTIGRAVITY_API_KEY",
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "GOOGLE_APPLICATION_CREDENTIALS",
    "GOOGLE_GENAI_USE_VERTEXAI",
    "CLAUDE_CODE_USE_BEDROCK",
    "CLAUDE_CODE_USE_VERTEX",
    "CLAUDE_CODE_USE_FOUNDRY",
    "CLAUDECODE",
    "CLAUDE_PID",
    "CLAUDE_EFFORT",
    "CLAUDE_CODE_ENTRYPOINT",
    "CLAUDE_CODE_SESSION_ID",
)
# CLAUDE_CODE_OAUTH_TOKEN is a subscription login, so it reaches Claude like the stored login.
KEPT = ("HOME", "PATH", "SYSTEMROOT", "CLAUDE_CONFIG_DIR", "CODEX_HOME", "CLAUDE_CODE_OAUTH_TOKEN")


def set_learner_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in FORBIDDEN:
        monkeypatch.setenv(name, "1")
    monkeypatch.setenv("SYSTEMROOT", r"C:\Windows")
    monkeypatch.setenv("HOME", "/home/learner")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", "/custom/claude")
    monkeypatch.setenv("CODEX_HOME", "/custom/codex")
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "subscription-login")


def assert_only_the_login_is_used(names: set[str]) -> None:
    assert set(KEPT) <= names
    assert not names & set(FORBIDDEN)
