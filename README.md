# Рекомендации книг и короткие ссылки

Два сервиса на Python можно проверить вместе. Первый подбирает книги по жанру. Второй создаёт короткую ссылку на страницу с подборкой. При каждом переходе по одной и той же ссылке список книг может меняться.

[ЛР3 · Рекомендации](#books) · [ЛР4 · Короткие ссылки](#links) · [Совместный запуск](#demo) · [Результаты проверок](#checks)

<a name="books"></a>

## ЛР3 · Рекомендации книг

### 01. Путь запроса

Пользователь выбирает фантастику и просит две книги. **Marketplace** принимает запрос по HTTP, **Recommendations** выбирает книги из каталога в памяти.

```mermaid
flowchart LR
    A["Браузер"] -->|"HTTP · 8000"| B["Marketplace · FastAPI"]
    B -->|"gRPC · 50051"| C["Recommendations"]
    C -->|"Protobuf"| B
    B -->|"HTML или JSON"| A
```

| Вход | Что получает пользователь |
| --- | --- |
| `GET /?category=science_fiction` | HTML-страницу с тремя книгами |
| `GET /api/v1/recommendations?user_id=1&category=science_fiction&max_results=2` | Две книги в JSON |

Один из [ответов при проверке](lab3_grpc/docs/evidence/local-check.log) выглядел так.

```json
[
  {"id": 8, "title": "Solaris"},
  {"id": 6, "title": "Ender's Game"}
]
```

### 02. Контракт двух сервисов

В [recommendations.proto](lab3_grpc/microservices/protos/recommendations.proto#L12-L30) описаны поля запроса, формат ответа и удалённый метод.

```protobuf
message RecommendationRequest {
  int32 user_id = 1;
  BookCategory category = 2;
  int32 max_results = 3;
  repeated int32 exclude_ids = 4;
}

service Recommendations {
  rpc Recommend (RecommendationRequest) returns (RecommendationResponse);
}
```

Число `3` у `max_results` обозначает **номер поля**. В нашем запросе значение этого поля равно `2`. Поле `exclude_ids` содержит список книг, которые нужно пропустить.

[generate.py](lab3_grpc/generate.py#L9-L23) компилирует схему для обоих сервисов. В отдельном [опыте с сериализацией](lab3_grpc/docs/evidence/practice.log) запись книги «Солярис» заняла **100 байт в Protobuf** и **243 байта в JSON**. После декодирования исходный и восстановленный объекты совпали.

### 03. Вызов из Marketplace

[HTTP-обработчик](lab3_grpc/microservices/marketplace/marketplace.py#L59-L69) принимает от 1 до 10 книг. Затем [fetch_recommendations](lab3_grpc/microservices/marketplace/marketplace.py#L44-L56) переводит название категории в значение перечисления и вызывает удалённый метод.

```python
request = RecommendationRequest(
    user_id=user_id, category=CATEGORIES[category], max_results=max_results
)
response = await stub.Recommend(request, timeout=2.0)
```

`stub` — сгенерированный клиент gRPC. Marketplace [открывает канал при запуске](lab3_grpc/microservices/marketplace/marketplace.py#L30-L38) и использует его для последующих запросов. Время ожидания одного вызова ограничено двумя секундами.

### 04. Как выбираются книги

В [каталоге фантастики](lab3_grpc/microservices/recommendations/recommendations.py#L17-L22) четыре книги. Сервер [фильтрует список и делает случайную выборку](lab3_grpc/microservices/recommendations/recommendations.py#L40-L43) без повторов.

```python
excluded = set(request.exclude_ids)
books = [book for book in books if book.id not in excluded]
num_results = min(request.max_results, len(books))
return RecommendationResponse(recommendations=random.sample(books, num_results))
```

| Запрошено | Исключены | Остались в каталоге после фильтра | Результат |
| --- | --- | --- | --- |
| 2 | Нет | 5, 6, 7, 8 | Две разные книги |
| 2 | 5, 6, 7 | 8 | Только «Солярис» |
| 2 | 5, 6, 7, 8 | Пусто | Пустой список |

Исключения доступны при прямом вызове gRPC. В HTTP API параметра `exclude_ids` пока нет. Сервис принимает `user_id`, но персонализация по истории пользователя пока не реализована.

### 05. Совместимость и отказ сервиса

[Старый клиент](lab3_grpc/compatibility/old_marketplace.py#L5-L11) использует схему без поля № 4. Новый сервер получает пустой список исключений и продолжает отвечать.

| Сценарий | Результат | Где принимается решение |
| --- | --- | --- |
| Старый Marketplace вызывает новый сервер | `200` | Новый сервер читает отсутствующее поле как пустой список |
| Пользователь запрашивает 50 книг | `422` | FastAPI проверяет диапазон |
| Сервер gRPC возвращает `INVALID_ARGUMENT` | `400` | Marketplace преобразует ошибку |
| Recommendations остановлен | `503` | Marketplace отвечает на запрос книг |
| В этот же момент запрошена схема `/openapi.json` | `200` | Схему выдаёт сам Marketplace |

[Проверка с двумя процессами](lab3_grpc/run_local.py#L73-L92) · [Потоковые методы gRPC](lab3_grpc/stats_server.py#L10-L32) · [Отчёт о практике](lab3_grpc/REPORT.md)

---

<a name="links"></a>

## ЛР4 · Короткие ссылки

### 06. От URL до записи в Redis

Для адреса `https://example.org/` на пустом стенде сервис выдаёт код **8198d1**. По нему можно узнать адрес назначения или сразу перейти на страницу.

```mermaid
flowchart LR
    A["FastAPI"] -->|"Проверенный URL"| B["LinkRepository"]
    B -->|"Ключ и адрес"| C["RedisClient"]
    C -->|"SET NX / GET"| D[("Redis")]
```

| Файл | Задача |
| --- | --- |
| [app.py](lab4_url_shortener/url_shortener/app.py#L13-L48) | Проверить адрес и сформировать HTTP-ответ |
| [repository.py](lab4_url_shortener/url_shortener/repository.py#L12-L28) | Выбрать код и обработать совпадения |
| [redis_client.py](lab4_url_shortener/url_shortener/redis_client.py#L4-L15) | Выполнить асинхронные команды Redis |

### 07. Создание ссылки

```http
POST /links HTTP/1.1
Content-Type: application/json

{"url":"https://example.org/"}
```

Тип `HttpUrl` в Pydantic допускает адреса HTTP и HTTPS. После нормализации [репозиторий вычисляет код](lab4_url_shortener/url_shortener/repository.py#L16-L23) из первых шести шестнадцатеричных символов SHA-256.

```python
base_code = sha256(url.encode("utf-8")).hexdigest()[:6]
```

Redis хранит пару `link:8198d1` → `https://example.org/`. При стандартном `BASE_URL` приложение возвращает **201 Created**.

```json
{"code":"8198d1","short_url":"http://localhost:8080/8198d1"}
```

### 08. Если код уже занят

[Запись с параметром NX](lab4_url_shortener/url_shortener/redis_client.py#L11-L12) проходит только для свободного ключа. Redis проверяет наличие ключа и записывает значение одной командой.

```python
if await self._redis.set_if_absent(f"link:{code}", url):
    return code
if await self.get(code) == url:
    return code
```

| Состояние ключа | Действие |
| --- | --- |
| Ключ свободен | Сохранить адрес и вернуть код |
| Сохранён тот же URL | Вернуть прежний код без второй записи |
| Сохранён другой URL | Оставить его на месте и попробовать `8198d1-1`, затем `8198d1-2` и далее |
| Все 100 вариантов заняты другими адресами | Вернуть `503` |

[Тест на совпадение кодов](lab4_url_shortener/tests/test_links.py#L66-L79) заранее занимает ключ другим адресом и проверяет, что новый код возвращает нужный URL, а прежнее значение в Redis сохранилось.

### 09. Просмотр и переход

Оба маршрута [ищут URL по одному ключу](lab4_url_shortener/url_shortener/app.py#L51-L71). Отличается ответ.

| Запрос | Ответ | Действие клиента |
| --- | --- | --- |
| `GET /links/8198d1` | `200` и JSON с полями `code`, `url` | Показать адрес назначения |
| `GET /8198d1` | `307` и заголовок `Location: https://example.org/` | Перейти по адресу |
| `GET /links/unknown` | `404` | Сообщить, что ссылка не найдена |
| `POST /links` с телом `{"url":"example"}` | `422` | Исправить адрес |

В [тесте перенаправления](lab4_url_shortener/tests/test_links.py#L22-L46) автоматический переход отключён. Так можно проверить первый ответ сервиса и точное значение `Location`.

### 10. Перезапуск приложения

В [Docker Compose](lab4_url_shortener/compose.yaml) FastAPI и Redis работают в разных контейнерах. Что произойдёт со ссылкой, если перезапустить только FastAPI?

```text
До перезапуска       GET link:8198d1 в Redis    → https://example.org/
Перезапуск           docker compose restart app
После перезапуска    GET /8198d1 по HTTP        → 307 Temporary Redirect
```

Ссылка остаётся доступной, пока Redis хранит запись. Этот опыт проверяет перезапуск приложения. Сохранность данных после пересоздания контейнера Redis зависит от настроек хранения.

---

<a name="demo"></a>

## 11. Короткая ссылка на подборку книг

При запущенных проектах можно сократить адрес страницы фантастики. Для этого достаточно двух локальных серверов.

```bash
curl --json '{"url":"http://127.0.0.1:8000/?category=science_fiction"}' \
  http://127.0.0.1:8080/links
```

Откройте `short_url` из ответа в браузере. Сервис ссылок вернёт **307**, после чего Marketplace запросит книги по gRPC и покажет три названия. При повторном переходе адрес останется тем же, а подборка может измениться.

<details>
<summary><strong>Запуск обоих проектов через Docker Compose</strong></summary>

Из корня репозитория выполните команды в двух терминалах.

**ЛР3**

```bash
cd lab3_grpc/microservices
docker compose -p proga-grpc up --build --wait
```

**ЛР4**

```bash
cd lab4_url_shortener
docker compose up --build -d
curl --retry 10 --retry-all-errors -fsS http://127.0.0.1:8080/openapi.json -o /dev/null
```

Оба сервиса готовы, когда открываются [страница книг](http://127.0.0.1:8000/) и [документация сервиса ссылок](http://127.0.0.1:8080/docs). Для остановки выполните `docker compose -p proga-grpc down` в первом терминале и `docker compose down` во втором.

</details>

<a name="checks"></a>

## Результаты проверок

| Проект | Локальная проверка | Материалы |
| --- | --- | --- |
| ЛР3 | 22 теста пройдены. Отдельно проверены старый клиент и отказ Recommendations | [Журнал](lab3_grpc/docs/evidence/local-check.log) · [Запуск и тесты](lab3_grpc/README.md) |
| ЛР4 | 11 тестов пройдены. Проверены повторы, совпадения кодов, перенаправления и ошибки | [Тесты](lab4_url_shortener/tests/test_links.py) · [Запуск и результаты](lab4_url_shortener/README.md) |

**Другие работы в репозитории** · [ЛР1. Удалённый импорт](lab1_remote_import/README.md) · [ЛР2. Weather Window](lab2_weather_window/README.md)
