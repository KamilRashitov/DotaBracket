# DotaBracket

Учебный проект: веб-платформа для организации турниров по Dota 2 на микросервисах.
Два режима: **симуляция** (матчи считаются по формулам) и **реальные игроки**
(пользователи с профилями, счёт вводит организатор).

## Архитектура

```
Браузер (nginx :3000)
   │
   ▼
API Gateway :8000  ── проверка JWT, маршрутизация, CORS, 503
   │
   ├─► Auth Service        :8001  ── auth_db        (пользователи, токены, профили)
   ├─► Team Service        :8002  ── team_db        (команды, участники, приглашения)
   ├─► Tournament Service  :8003  ── tournament_db  (турниры, сетка)
   └─► Match Service       :8004  ── match_db       (матчи, карты)
```

- У каждого сервиса **своя БД**, внешних ключей между БД нет, только UUID-ссылки.
- Сервисы общаются по REST (httpx). Tournament Service вызывает Team Service
  (данные и сила команды) и Match Service (симуляция или ручной счёт).
- Внутренние вызовы защищены общим ключом `X-Internal-Key`, Gateway его отбрасывает.

## Стек

Python, FastAPI, Pydantic v2, SQLAlchemy 2.0 (sync), Alembic, PostgreSQL,
JWT (access 15 минут + refresh 7 дней с ротацией), bcrypt, httpx, Docker Compose, pytest.
Фронтенд: статичная страница (HTML, CSS, JS) за nginx.

## Запуск

1. Скопировать `.env.example` в `.env` и заполнить значения
   (`JWT_SECRET`, `ORGANIZER_INVITE_CODE`, `INTERNAL_KEY`).
2. Запустить:
   ```
   docker compose up -d --build
   ```
3. Заполнить демо-данными:
   ```
   powershell -ExecutionPolicy Bypass -File scripts\seed.ps1
   ```
4. Открыть http://localhost:3000. Вход: `user1@gmail.com` / `password123`.

Порты 8001-8004 открыты для разработки (Swagger на `/docs`). В продакшене наружу
должен смотреть только Gateway.

## Основные правила

- **Формулы.** Игрок: `0.25*mechanics + 0.15*laning + 0.25*teamfight + 0.20*game_sense + 0.15*teamwork`.
  Команда: среднее игроков × `(1 + (coach.game_sense + coach.teamwork) / 2000)`.
  Карта: побеждает больший `power × uniform(0.85, 1.15)`. BO1 до 1 победы, BO3 до 2.
- **Команда:** 5 игроков и 1 тренер, характеристики 1-100, ники уникальны.
- **Форматы:** одна сетка или верхняя и нижняя (double elimination), 4/8/16 команд.
- **Симуляция приватна:** турниры и команды видит только создатель.
  Любой пользователь может создать симуляционный турнир и записать свои команды.
- **Реальный режим:** турниры создаёт организатор, команды собираются приглашениями
  по нику, одна команда от пользователя на турнир, счёт вводит организатор.

## Тесты

```
pip install pytest fastapi pydantic-settings sqlalchemy
python -m pytest tests/team
python -m pytest tests/match
python -m pytest tests/tournament
```

## Скрипты

| Скрипт | Что делает |
|---|---|
| `scripts\seed.ps1` | пользователи, 8 команд, демо-турнир |
| `scripts\create_teams.ps1 -Count N` | N полных симуляционных команд для user1 |
| `scripts\demo_tournament.ps1 -Teams N -Format double` | создать и запустить турнир |
| `scripts\play_tournament.ps1 -TournamentId <id>` | сыграть турнир до конца |
| `scripts\create_real_teams.ps1 -Count N` | реальные команды с игроками |
| `scripts\demo_real_tournament.ps1` | реальный турнир |
| `scripts\check_gateway.ps1` | проверка правил Gateway |

## Известные ограничения

- Нет отмены результата матча и смены пароля.
- Гранд-финал в один матч (без повторной игры).
- Нет асинхронных событий (RabbitMQ): общение только через REST.
- Порты внутренних сервисов открыты для разработки.