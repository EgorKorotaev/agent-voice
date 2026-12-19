# Agent Voice 0.2.1

## Русский

В 0.2.1 сборщик переехал в `scripts/`, описание выпуска — в `docs/`. Команды установки, пути MCP и формат данных прежние.

### 0.2.0

Добавлен запуск на Linux x86-64 с Python 3.12. Доступны русская речь на CPU, браузерная консоль, MCP и кодирование Ogg/Opus. Диктор сохраняется между запусками. Harness Bridge 0.1.0 проверяет версию сервиса до отправки текста. Свой токен Telegram нужен только при самостоятельной отправке из Agent Voice.

[Руководство](README.md) · [Установка](../README.md#установка) · [Модель](https://github.com/snakers4/silero-models/blob/master/LICENSE) · [Правила распространения](https://github.com/EgorKorotaev/agent-voice/blob/v0.2.0/LICENSE)

Это первый выпуск исходников под GPL-3.0-only. Код, полученный в версиях 0.1.0–0.1.2, сохраняет [условия MIT](../LICENSE-MIT). Архивы прежних версий остаются без изменений для проверки обновлений. Сохраняйте уведомления сторонних компонентов при передаче сборки.

## English

In 0.2.1 the build script lives under `scripts/` and release notes under `docs/`. Installation commands, MCP paths and data formats are unchanged.

### 0.2.0

Linux x86-64 now supports CPU synthesis, the browser console, MCP and Ogg/Opus encoding on Python 3.12. Synthesis remains in Russian. Your default speaker survives restarts. Harness Bridge 0.1.0 checks the service protocol before handing over text. Only standalone Telegram delivery needs a separate bot configuration.

[User guide](README.en.md) · [Installation](../README.en.md#installation) · [Model terms](https://github.com/snakers4/silero-models/blob/master/LICENSE) · [Source license](https://github.com/EgorKorotaev/agent-voice/blob/v0.2.0/LICENSE)

This is the first GPL-3.0-only source release. Copies obtained under MIT in 0.1.0–0.1.2 retain [those terms](../LICENSE-MIT). Keep older archives intact for the updater and retain third-party notices when distributing builds.

## Проверенные платформы · Tested platforms

Проверки без трея прошли в Windows 11 x64 и Ubuntu 26.04 x86-64 под WSL2. Для синтеза использованы Python 3.12 и русская модель Silero v5_6_ru. Проверены локальный веб-сервис, подключение MCP через стандартные потоки, экспорт WAV с таймингами и кодирование Ogg/Opus. В связке с Harness Bridge 0.1.0 проверена имитация доставки в Telegram. Проверка на телефоне и обновление через видимый трей ещё предстоят.

Headless checks ran on Windows 11 x64 and Ubuntu 26.04 x86-64 under WSL2 with Python 3.12 and Silero v5_6_ru. The checks covered the local web service, stdio MCP connection, timed WAV export and Ogg/Opus encoding. Harness Bridge 0.1.0 used a simulated Telegram transport. Phone delivery and an update through the visible tray still need verification.

## Сборка и компоненты · Build and notices

```sh
python scripts/build_release.py
```

Используйте чистую копию Git и Python 3.12. На Windows нужны .NET 8 SDK, среда выполнения 8.0.30 и WebView2 SDK 1.0.3179.45. Обе поставки включают исходники. Файлы Windows в папке `licenses` содержат условия Microsoft и уведомления. Проверяйте версии пакетов при обновлении SDK. Модель и зависимости Python в архивы не входят.

Use a clean checkout and Python 3.12. Windows additionally requires the .NET 8 SDK with runtime packs 8.0.30 and WebView2 SDK 1.0.3179.45. The script creates the Linux archive on either OS and the Windows package on Windows. Both include the matching source. The Windows archive includes Microsoft license and notice files under `licenses`. Review the runtime pack versions before changing the SDK. Neither archive bundles Python dependencies or model weights. See [uv.lock](../uv.lock) for the full dependency list.
