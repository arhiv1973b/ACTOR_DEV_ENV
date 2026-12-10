# A2A-SYNC/1.0 — Reference Implementation & Compliance Test Suite

Самостоятельный Python-комплекс для защищённого запрос-ответного сопряжения двух изолированных агентов через доверенный API-шлюз (`Initiator` ↔ `Gateway` ↔ `Responder`) с проверкой реальных Git-объектов и криптографической верификацией.

## Структура проекта

- `schemas/messages.schema.json` — строгая JSON Schema Draft 2020-12 для 5 типов сообщений (`HELLO_INIT`, `HELLO_ACK`, `OBJECT_QUERY`, `OBJECT_REPLY`, `RELAY`).
- `a2a_sync/protocol.py` — каноническая сериализация (`canonical_json`), подпись/проверка Ed25519 (`sign_message`, `verify_message`), валидация схемы, проверка `timestamp_utc` и защита от повторного воспроизведения (`ReplayGuard`).
- `a2a_sync/gitops.py` — проверка реальных Git-объектов (`check_commit`), создание и изолированная проверка bundle (`create_bundle`, `verify_bundle`) без изменения исходных `refs` и без `git push`.
- `a2a_sync/agents.py` — `Initiator`, `Responder`, `run_responder()`.
- `gateway.py` — FastAPI + WebSocket шлюз маршрутизации сообщений с реестром сессий и аудит-логом.
- `tests/test_protocol.py` — `A2A-SYNC/1.0 Compliance Test Suite` на реальном Git-репозитории.

## Запуск тестов

```bash
python3 -m unittest discover -s tests -v
```
