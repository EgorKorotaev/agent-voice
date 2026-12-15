# Contributing to Agent Voice

[Report a bug](https://github.com/EgorKorotaev/agent-voice/issues/new?template=01-bug.yml) · [Suggest an idea](https://github.com/EgorKorotaev/agent-voice/issues/new?template=02-idea.yml) · [Open a pull request](https://github.com/EgorKorotaev/agent-voice/compare)

You can help with one example. If a sentence sounds wrong, share a short invented phrase, mark the stressed vowel in capitals and name the speaker. English and Russian are both welcome.

Use invented examples. Remove personal speech, tokens and local paths. Issues are public. If a security concern involves private information, use GitHub’s private vulnerability reporting option when available.

### Sending a change

1. [Set up a development copy](README.en.md#installation). For changes to speech markup, include a small [example](examples/performance.json).
2. Keep the patch focused. Add a test and update the English and Russian instructions if behavior changes.
3. Run `python -m unittest discover -s tests` from your project environment. Tell us which OS and voice you tried, what you simulated and what you could verify.

## Как помочь

Если диктор ошибся, приведите короткую вымышленную фразу, укажите голос и выделите ударную гласную заглавной буквой. Можно [сообщить об ошибке](https://github.com/EgorKorotaev/agent-voice/issues/new?template=01-bug.yml) или [предложить идею](https://github.com/EgorKorotaev/agent-voice/issues/new?template=02-idea.yml) по-русски. Обсуждения открыты. Используйте вымышленные примеры. Уберите личные записи, токены и пути к файлам.

Для правки подготовьте [окружение](README.md#установка), добавьте тест и обновите инструкции на обоих языках. Запустите `python -m unittest discover -s tests`. В описании укажите ОС, диктора и что удалось проверить. Уточните, использовалась ли реальная модель.
