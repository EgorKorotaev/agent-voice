---
name: agent-voice
description: Озвучивай русские реплики через Agent Voice MCP, когда пользователь просит говорить вслух на Windows, Linux или отправить голосовое сообщение через настроенный Telegram. Use Agent Voice MCP when the user explicitly asks for Russian speech on Windows or Linux, or a voice note in the configured Telegram chat.
---

## Русский

Для устного диалога вызывай `speak`. При первом подключении или жалобе на тишину проверь `voice_status`. В `listeners` видны подключённые окна. Для воспроизведения открой окно голоса из трея или веб-консоль. Браузер может запросить первое нажатие «Воспроизвести». Ноль слушателей означает, что звук никому не доставлен.

Передавай массив `blocks` в порядке исполнения. Пиши числа словами, а иностранные имена — кириллицей по произношению. Для вопроса можно выделить фокус звёздочками, например `Это *ты* звонил?`. Используй `ё`, а при неоднозначности ставь `+` перед ударной гласной. Обычная реплика помещается в один блок `say`. Обычно пропускай `speaker`, чтобы использовать голос, выбранный владельцем или настроенный для этого агента. Для разовой смены доступны `aidar`, `baya`, `kseniya`, `xenia`, `eugene` в порядке таблицы Silero.

В утверждении выдели `**слово**`, когда уточняешь или противопоставляешь что-то важное: `Я приду **завтра**.` Восклицание передаётся знаком `!` на конце. Для обычной повествовательной речи оставляй текст без разметки.

```json
{
  "blocks": [
    {"type":"event","kind":"expression","value":"warm","anchor":"next_start"},
    {"type":"say","text":"Слышишь?","pitch":"high"},
    {"type":"pause","ms":350},
    {"type":"say","text":"Тогда продолжим.","rate":"medium"}
  ]
}
```

`previous_end` привязывает событие к концу предыдущего слова, `next_start` — к началу следующего. Для мимики доступны `neutral`, `joy`, `warm`, `sad`, `angry`, `surprised`, `sleepy`, `serious`, `still`. Блок `emoji_burst` использует тот же формат события с эмодзи в поле `value`. Указывай паузы в миллисекундах от 1 до 10000.

`telegram_voice` появляется, когда владелец настроил бота и чат. Используй его для явной просьбы отправить голосовое в этот чат. Результат успешной отправки содержит `message_id`. При сетевом сбое после отправки проверь доставку перед повтором.

## English

Use `speak` for a request to play Russian speech locally. On first use or if the user hears nothing, check `voice_status`. The `listeners` field shows connected players. The voice window or browser console must be open to hear the result. A browser may need an initial click on **Воспроизвести** (Play).

Pass `blocks` in order. A single `say` block works for a normal line. Use Russian text and write numbers and unfamiliar names as they should sound. Use `ё` where appropriate and place `+` before a stressed vowel if pronunciation is ambiguous. Use `Это *ты* звонил?` for question focus, `Я приду **завтра**.` to emphasize a correction and a final `!` for an exclamation. Plain narration needs no markup.

Omit `speaker` for the configured default. A one-time choice may be `aidar`, `baya`, `kseniya`, `xenia` or `eugene`. The example above shows a warm expression, a short question, a pause of 350 milliseconds and a second phrase.

A pause takes 1 to 10,000 milliseconds. Anchor an event at `next_start` for the next word or `previous_end` for the end of the last word. Use `expression` with `neutral`, `joy`, `warm`, `sad`, `angry`, `surprised`, `sleepy`, `serious` or `still`. Use `emoji_burst` with an emoji in `value`.

Use `telegram_voice` only when explicitly asked to send a voice note to the configured Telegram chat. A successful send returns `message_id`. If the connection drops, verify delivery before retrying. When Harness Bridge handles delivery, leave playback and sending to the bridge.
