# Лабораторная работа 4. Сервис сокращения ссылок

FastAPI принимает абсолютные HTTP- и HTTPS-адреса и хранит соответствия в Redis. По короткому коду можно получить исходный URL в JSON или перейти на него.

## Запуск

Выполняйте команды из каталога `lab4_url_shortener`. Для запуска стенда нужны Docker и Docker Compose. Для локального запуска и тестов также нужен uv.

```sh
docker compose up --build -d
```

Swagger UI доступен по адресу [http://localhost:8080/docs](http://localhost:8080/docs), схема — по адресу [http://localhost:8080/openapi.json](http://localhost:8080/openapi.json). Compose запускает приложение после успешной проверки Redis командой `redis-cli ping`.

| Переменная | Назначение | По умолчанию | Значение в Compose |
| --- | --- | --- | --- |
| `REDIS_URL` | Адрес Redis и номер базы | `redis://localhost:6379/0` | `redis://redis:6379/0` |
| `BASE_URL` | Внешний адрес сервиса для формирования `short_url` | `http://localhost:8080` | Значение из окружения или `http://localhost:8080` |

Чтобы запустить FastAPI локально, остановите приложение Compose, если оно занимает порт 8080, и поднимите отдельный Redis.

```sh
docker run --rm -d --name shortener-redis -p 127.0.0.1:6379:6379 redis:7-alpine
docker exec shortener-redis redis-cli PING
uv sync --locked
uv run --locked python --version
uv run --locked uvicorn url_shortener.app:app --reload --port 8080
```

После локальной проверки остановите Uvicorn и выполните `docker stop shortener-redis`. Стенд Compose останавливается командой `docker compose down`.

## Проверка API

Команды рассчитаны на shell с синтаксисом Bash. Те же запросы можно отправить из Swagger UI.

```sh
curl -i --json '{"url":"https://example.org/"}' http://localhost:8080/links
curl -i http://localhost:8080/links/8198d1
curl -i http://localhost:8080/8198d1
curl -i http://localhost:8080/links/unknown
curl -i http://localhost:8080/unknown
curl -i --json '{"url":"example"}' http://localhost:8080/links
```

На чистом стенде создание вернёт `201` и `{"code":"8198d1","short_url":"http://localhost:8080/8198d1"}`. Повторный POST для этого URL вернёт тот же код. Поиск вернёт `200` с полями `code` и `url`, а переход — `307` с заголовком `Location: https://example.org/`. Два запроса к неизвестному коду вернут `404`, запрос с некорректным URL — `422`.

Чтобы проверить, что ссылка переживает перезапуск приложения, оставьте Redis запущенным.

```sh
docker compose exec -T redis redis-cli GET link:8198d1
docker compose restart app
curl --retry 5 --retry-all-errors -i http://localhost:8080/8198d1
```

### Как воспроизвести коллизию

На чистом стенде займите ключ с кодом `3d5d36`, соответствующим адресу `https://example.net/lab4-collision`. Затем отправьте этот адрес в API.

```sh
docker compose exec -T redis redis-cli SET link:3d5d36 https://example.com/ NX
curl -i --json '{"url":"https://example.net/lab4-collision"}' http://localhost:8080/links
curl -i http://localhost:8080/links/3d5d36-1
docker compose exec -T redis redis-cli GET link:3d5d36
```

POST вернёт `201` с кодом `3d5d36-1`. Поиск по новому коду вернёт `https://example.net/lab4-collision`. Под исходным ключом останется `https://example.com/`.

Репозиторий вычисляет базовый код по первым шести шестнадцатеричным символам SHA-256 от нормализованного URL. Redis резервирует каждый кандидат атомарной командой `SET NX`. Сервис проверяет исходный код и суффиксы от `-1` до `-99`. Если все кандидаты заняты другими адресами, API возвращает `503`.

## Тесты

```sh
docker run --rm -d --name shortener-test-redis -p 127.0.0.1:6380:6379 redis:7-alpine
docker exec shortener-test-redis redis-cli PING
uv run --locked pytest -q
docker stop shortener-test-redis
```

Перед каждым тестом фикстура очищает только базу 15 отдельного контейнера на порту 6380. Тесты проверяют создание и поиск, перенаправление, валидацию, неизвестный код, повторный POST, коллизию, исчерпание кодов и доступность документации.

## Результаты проверок

- На Python 3.11.15 с Redis 7 прошли 11 тестов. Starlette выдала предупреждение об устаревании поддержки `httpx` в `TestClient`. Зависимость используется по условию лабораторной.
- Docker Compose собрал образ и запустил приложение после готовности Redis. Swagger UI открылся, POST вернул `201` с кодом `8198d1`, а поиск в API и Redis вернул `https://example.org/`.
- После `docker compose restart app` короткая ссылка вернула `307` с заголовком `Location: https://example.org/`.
