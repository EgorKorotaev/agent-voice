# Agent Voice

**Русский** · [English](README.en.md)

[![Preview v0.2.1](https://img.shields.io/badge/preview-v0.2.1-725AC1)](https://github.com/EgorKorotaev/agent-voice/releases/tag/v0.2.1)
[![Linux x86-64](https://img.shields.io/badge/Linux-x86__64-225B56)](#linux)
[![Windows x64](https://img.shields.io/badge/Windows-x64-0078D4)](#установка)
[![Silero TTS 5.6 · CPU](https://img.shields.io/badge/Silero_TTS-5.6_%C2%B7_CPU-6554C0)](docs/speech.md)
[![MCP stdio](https://img.shields.io/badge/MCP-stdio-333333)](docs/agent.md)
[![Telegram Bot API](https://img.shields.io/badge/Telegram-Bot_API-229ED9?logo=telegram&logoColor=white)](#telegram)
[![GPL-3.0-only](https://img.shields.io/badge/license-GPL--3.0--only-298355)](LICENSE)

Agent Voice озвучивает русские реплики ИИ-агентов на Windows x64 и Linux x86-64. Silero синтезирует речь локально на CPU. В окне рядом с системным треем или в браузере слова подсвечиваются в такт речи. В сценарии можно менять темп, высоту голоса и мимику, расставлять паузы и эмодзи.

**Скачать v0.2.1** · [Windows x64](https://github.com/EgorKorotaev/agent-voice/releases/download/v0.2.1/Agent-Voice-0.2.1-windows-x64.zip) · [Linux x86-64](https://github.com/EgorKorotaev/agent-voice/releases/download/v0.2.1/Agent-Voice-0.2.1-linux-x86_64.tar.gz) · [SHA-256](https://github.com/EgorKorotaev/agent-voice/releases/download/v0.2.1/SHA256SUMS.txt)

[![Слушай. 350 ms. Получилось!](.github/timeline.svg)](examples/performance.json)

В [примере сцены](examples/performance.json) диктор говорит «Слушай», делает паузу в 350 мс и меняет выражение лица на слове «Получилось!». Подключите [Harness Bridge](https://github.com/EgorKorotaev/harness-bridge), чтобы слушать ответы Codex и OpenCode в Telegram.

| Что хотите сделать | С чего начать |
|---|---|
| Услышать первую реплику | [Установить приложение](#установка) и [выбрать голос](#первая-реплика) |
| Дать агенту возможность говорить | [Подключить MCP](#подключение-агента) |
| Отправить голосовое сообщение | [Настроить Telegram](#telegram) |
| Встроить синтез в своё приложение | [Получить WAV и временную шкалу](#формат-и-проверка) |

Проект Егора Коротаева. Голосовой движок, веб-консоль и трей выделены из Lynne2. Ранний вариант инструментов SSML использовался в WebHex и Lynne. [Профиль автора](https://github.com/EgorKorotaev)

Для первого знакомства попробуйте сцену с мимикой и субтитрами. Для подключения своего агента есть примеры аргументов MCP, а для собственного проигрывателя — экспорт WAV и временной шкалы. [Руководство и материалы Silero](docs/README.md) · [Инструкция для агента](docs/agent.md) · [Пример сцены](examples/performance.json)

## Установка

Перейдите к установке для [Windows](#windows) или [Linux](#linux). [Изменения в 0.2.1](docs/RELEASE.md).

### Windows

**Из релиза.** Скачайте архив `Agent-Voice-…-windows-x64.zip` из раздела **Assets**, распакуйте в постоянную папку и запустите `Install.cmd`. В архиве уже есть собранный трей с .NET, MCP-сервер, скилл, Telegram-отправитель и примеры. Установщик подготовит Python и скачает CPU-зависимости и веса Silero. Затем откройте `dist\desktop\AgentVoice.Desktop.exe`. Для встроенного окна требуется Microsoft Edge WebView2 Runtime. [Скачать предварительную версию 0.2.1](https://github.com/EgorKorotaev/agent-voice/releases/tag/v0.2.1)

**Из исходников.** Для сборки трея нужны .NET 8 SDK и Microsoft Edge WebView2 Runtime. Для режима с обычным браузером достаточно Windows x64 с PowerShell и curl.exe. Из корня клона запустите в PowerShell одну из команд.

```powershell
.\setup.ps1                 # голос, MCP, Telegram и сборка трея
.\setup.ps1 -WithoutTray    # голос, MCP, Telegram и веб-консоль
```

Если Windows блокирует запуск локальных скриптов, можно запустить установщик в отдельном процессе командой `powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1`. Установщик использует uv из PATH или загружает проверенную версию для текущего пользователя. Он подбирает Python 3.12, создаёт в клоне `.venv`, устанавливает зависимости из `uv.lock` и скачивает `v5_6_ru.pt` с сервера Silero. Для архива uv и весов проверяется SHA-256. Модель занимает около 141 МиБ в `%LOCALAPPDATA%\AgentVoice\models`. Если модель уже есть, перед запуском укажите полный путь в `AGENT_VOICE_MODEL`. Эта переменная должна быть доступна и процессу сервера.

**Обновление.** В меню трея выберите **Проверить обновления**. Приложение обращается к GitHub по запросу. Перед установкой оно покажет версию, описание и размер загрузки двух архивов. После подтверждения оно проверит SHA-256, дождётся окончания речи и перезапустится. Голос, параметры окна, профиль WebView2 и файлы рядом с приложением сохраняются. Путь запуска MCP остаётся прежним. Если изменённый вручную файл требуется заменить, обновление остановится. В рабочей копии Git пункт открывает страницу нового релиза.

### Linux

Распакуйте `Agent-Voice-0.2.1-linux-x86_64.tar.gz` или откройте исходники этой версии. Установите [uv](https://docs.astral.sh/uv/getting-started/installation/) для своего пользователя. Прочитайте [условия Silero](https://github.com/snakers4/silero-models/blob/master/LICENSE) и отдельно сохраните [v5_6_ru.pt](https://models.silero.ai/models/tts/ru/v5_6_ru.pt) в `~/.local/share/agent-voice/models/`. Для уже установленной модели укажите абсолютный путь в `AGENT_VOICE_MODEL` при установке и запуске.

```sh
sh setup.sh
.venv/bin/agent-voice
```

Установщик проверяет контрольную сумму модели и готовит Python 3.12 с CPU-версиями библиотек. Для проверки на сервере оставьте процесс запущенным. Во втором терминале можно создать WAV и разметку по времени без воспроизведения.

```sh
.venv/bin/python examples/render.py examples/first-phrase.json sample.wav
.venv/bin/python -m unittest discover -s tests
```

В клиенте MCP укажите абсолютный путь к `.venv/bin/agent-voice-mcp`. Для самостоятельной отправки в [Telegram](#telegram) используйте `.venv/bin/agent-voice-telegram`. Harness Bridge 0.1.0 сам отправляет ответ и подключает установленную копию через `harness-bridge voice auto`. Чтобы обновиться, остановите Voice, распакуйте новый архив в другую папку и повторите установку. Для отката так же установите прежнюю версию. Настройки хранятся в `$XDG_DATA_HOME/agent-voice` или `~/.local/share/agent-voice`. Переменная `AGENT_VOICE_HOME` позволяет сменить папку.

Если `http://127.0.0.1:18765/health` недоступен, проверьте, работает ли сервер и свободен ли порт. Если не найдена модель, проверьте путь и контрольную сумму. Для удалённого доступа к [веб-консоли](http://127.0.0.1:18765/) используйте туннель SSH. Трей доступен в Windows.

## Первая реплика

1. Откройте **Agent Voice** из меню «Пуск» и выберите консоль в меню значка рядом с часами. Для работы без трея запустите `.\.venv\Scripts\agent-voice.exe` и откройте [локальную консоль](http://127.0.0.1:18765/).
2. Выберите диктора и нажмите **Послушать голос**. Доступны `aidar`, `baya`, `kseniya`, `xenia` и `eugene`. Первый синтез загружает модель в память. **Сделать основным** сохранит выбор для MCP и Telegram после перезапуска.
3. Вставьте [пример реплики](examples/first-phrase.json) в поле **Сценарий реплики**. Нажмите **Сгенерировать**, затем **Воспроизвести**. Попробуйте изменить темп и высоту, включить автоударения и автоматическую «ё».

Все открытые проигрыватели получают одну и ту же речь. В меню значка можно показать окно голоса, включить **Запускать вместе с Windows** или выбрать **Выход**. Настройки хранятся в `%LOCALAPPDATA%\AgentVoice`. Если вы перенесли исполняемый файл отдельно от папки с `.venv`, укажите полный путь к Python в `AGENT_VOICE_PYTHON`.

## Подключение агента

В MCP-клиенте добавьте stdio-сервер с командой, которую напечатал установщик. Например, для клона в `C:\Tools\agent-voice` запись в TOML выглядит так.

```toml
[mcp_servers.agent-voice]
command = 'C:\Tools\agent-voice\.venv\Scripts\agent-voice-mcp.exe'
```

Для отдельного агента можно указать `AGENT_VOICE_SPEAKER` в окружении его MCP-сервера. Этот выбор имеет приоритет над общим голосом, а явный параметр `speaker` задаёт голос одной реплики.

Скопируйте папку `skills/agent-voice` в каталог скиллов клиента, для Codex это `~/.codex/skills/`. Запустите трей или веб-сервис и откройте проигрыватель. В новой сессии агента попросите «Скажи вслух: проверка связи». Инструмент `voice_status` показывает модель и слушателей, а `speak` возвращает длительность и число получателей. Эти показатели подтверждают доставку в проигрыватель. Громкость и выбор колонок задаёт Windows.

## Telegram

Этот раздел нужен для самостоятельной отправки из Agent Voice. Если другое приложение само отправляет голосовые и использует только синтез, токен и ID чата остаются у этого приложения.

Отправитель использует Bot API и говорит в один выбранный владельцем чат. Создайте бота через @BotFather, откройте с ним диалог или добавьте его в нужную группу с правом отправки. Задайте `AGENT_VOICE_BOT_TOKEN` и `AGENT_VOICE_CHAT_ID` в окружении процесса. Для MCP эти значения должны быть доступны самому stdio-серверу при запуске. Числовой ID личного чата можно получить из `message.chat.id` в обновлениях своего бота после команды /start. У публичного канала можно указать @username.

При работающем локальном сервисе команда отправляет один файл Ogg/Opus и выводит идентификатор сообщения. Кодирование выполняет libsndfile из Python-пакета soundfile.

```powershell
.\.venv\Scripts\agent-voice-telegram.exe "Проверка голосовой связи."
```

С настроенными переменными MCP также предоставляет `telegram_voice` для того же чата. При потере связи проверьте чат перед повтором, чтобы избежать дубля. Храните токен вне репозитория. [Telegram sendVoice](https://core.telegram.org/bots/api#sendvoice)

## Формат и проверка

`POST /api/synthesize` принимает `{"performance":{"version":1,"blocks":[{"type":"say","text":"Добрый вечер."}]}}` и возвращает WAV в base64, интервалы слов и визуальные события. `POST /api/speak` передаёт реплику подписчикам `/ws/playback`, разбивая длинную речь для последовательного воспроизведения. Времена получаются из длительностей символов внутри модели. Если исходные слова расходятся с нормализацией Silero, сервис сохраняет звук и интервалы модели и опускает события с неоднозначной привязкой.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

## Авторство и условия использования

Начиная с 0.2.0 исходники Agent Voice распространяются по [GPL-3.0-only](LICENSE). Мы выбрали её, чтобы получатели распространяемых изменений тоже могли изучать, дорабатывать и передавать программу на тех же условиях. Для версий с 0.1.0 по 0.1.2 сохраняется [MIT](LICENSE-MIT). Код можно использовать и в коммерческих целях. [Сторонние компоненты и сборка](docs/RELEASE.md).

Модель распространяет Silero. Установщик загружает её отдельно по адресу из каталога производителя. Для `v5_6_ru` Silero указывает основную лицензию своего репозитория. Прочитайте её условия, в том числе ограничения коммерческого использования. [Каталог моделей](https://github.com/snakers4/silero-models/blob/master/models.yml) · [Лицензия Silero](https://github.com/snakers4/silero-models/blob/master/LICENSE)

## Обратная связь

Съехало ударение? Напишите короткую придуманную фразу и выделите нужную гласную заглавной буквой. Укажите диктора. Голосовая запись не нужна. Пишите по-русски или по-английски.

[Ошибка](https://github.com/EgorKorotaev/agent-voice/issues/new?template=01-bug.yml) · [Идея](https://github.com/EgorKorotaev/agent-voice/issues/new?template=02-idea.yml) · [Произношение](https://github.com/EgorKorotaev/agent-voice/issues/new?template=03-speech.yml) · [Как помочь](https://github.com/EgorKorotaev/agent-voice/blob/main/CONTRIBUTING.md)
