# Установка Phrase Gym

На компьютере с macOS или Linux [установите uv](https://docs.astral.sh/uv/getting-started/installation/)
и выполните в терминале две команды.

```bash
uv tool install 'phrase-gym[coach]' --upgrade --python 3.13
phrase-gym run
```

Откройте <http://127.0.0.1:8000>. Пока занимаетесь, оставьте терминал открытым.
Для записи и прослушивания используйте браузер на Mac.

Чтобы остановить приложение, нажмите **Ctrl+C**. Для следующего запуска достаточно `phrase-gym run`.
Чтобы обновить Phrase Gym, [сделайте резервную копию](backup-and-restore.md) и повторите команду установки.

## Как подключить Coach {#coach}

Coach превращает текст в упражнения. Если вы [добавляете готовый урок](importing-phrases.md)
со всеми записями, можно обойтись без Coach.

На том же компьютере войдите в [Codex CLI](https://developers.openai.com/codex/cli),
[Claude Code](https://docs.anthropic.com/en/docs/claude-code) или
[Antigravity CLI](https://antigravity.google/). По умолчанию Coach пробует их в этом порядке.
Через Antigravity работает бесплатный Gemini. Он делает более простые карточки.

Coach отправляет текст выбранному сервису. Записи голоса остаются у вас.
**Antigravity может обращаться к другим файлам на компьютере, не спрашивая разрешения.**
Это касается и автоматического перехода на бесплатный Gemini, когда сервис по подписке недоступен.

Во втором терминале запустите `phrase-gym-coach`. Подготовка первой карточки может занять несколько
минут, пока [скачивается голос](piper-voice.md).

Для автозапуска при входе в систему остановите Coach сочетанием **Ctrl+C** и выполните
`phrase-gym-coach install`. Отключить автозапуск можно командой `phrase-gym-coach uninstall`.
