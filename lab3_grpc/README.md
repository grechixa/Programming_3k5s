# Лабораторная работа №3. RPC. gRPC. Protobuf

Локальная адаптация [учебного ноутбука «Protobuf_gRPC_практика»](https://drive.google.com/file/d/1Jm3R78LdC6KRbwZVnBy9fzYP8_r6RchC/view). Реализованы примеры практики, пять упражнений для самопроверки и компоненты развертывания.

**[Отчет о выполнении и развертывании](REPORT.md)** · [Журналы выполнения](docs/evidence/) · [Локальный ноутбук](practice.ipynb)

```mermaid
flowchart LR
    Client[Браузер / curl] -->|HTTP :8000| Marketplace[Marketplace / FastAPI]
    Marketplace -->|gRPC :50051| Recommendations[Recommendations]
```

## Локальный запуск

Нужен Python 3.12 или 3.13. Проверено на macOS с Python 3.13.15; контейнеры используют Python 3.12. Команды выполняются в терминале:

```bash
git clone https://github.com/grechixa/Programming_3k5s.git
cd Programming_3k5s/lab3_grpc
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python generate.py
python run_local.py
```

Открыть [главную страницу](http://127.0.0.1:8000/), [категорию фантастики](http://127.0.0.1:8000/?category=science_fiction) или [Swagger UI](http://127.0.0.1:8000/docs). `Ctrl+C` останавливает оба процесса.

```bash
curl 'http://127.0.0.1:8000/api/v1/recommendations?user_id=1&category=science_fiction&max_results=2'
```

Можно запустить процессы вручную в двух терминалах после активации окружения и генерации кода:

```bash
# Терминал 1, из lab3_grpc
python microservices/recommendations/recommendations.py
```

```bash
# Терминал 2, из lab3_grpc
python -m uvicorn marketplace:app --app-dir microservices/marketplace --host 127.0.0.1 --port 8000
```

Настройки: `PORT` — порт gRPC-сервера; `RECOMMENDATIONS_HOST` и `RECOMMENDATIONS_PORT` — адрес сервера для Marketplace. По умолчанию это `localhost:50051`.

## Проверки

Из `lab3_grpc`, с активным окружением:

```bash
python practice_demo.py      # части 1–5; временные gRPC-серверы останавливаются автоматически
python run_local.py --check # оба микросервиса, 22 теста, старый клиент, отказ backend
```

Для автоматической проверки должны быть свободны порты `50051`, `8000`, `8001`; `practice_demo.py` также использует `50052` и `50053`. В `run_local.py` порты можно изменить: `--grpc-port 51051 --http-port 8100 --legacy-port 8101`.

Отдельно, без запущенного Marketplace:

```bash
python -m pytest -q tests microservices/recommendations
```

Интеграционные тесты `microservices/marketplace` требуют оба сервиса. Для другого адреса задайте `MARKETPLACE_URL`.

## Docker Compose

Для контейнерного варианта нужен запущенный Docker Desktop или Docker Engine с Compose v2. Локальные Python-пакеты и сгенерированные заглушки для этого варианта не требуются.

```bash
cd microservices
docker compose -p proga-grpc up --build --wait
docker compose -p proga-grpc ps
docker compose -p proga-grpc exec -T recommendations pytest -q
docker compose -p proga-grpc exec -T marketplace pytest -q test_marketplace_integration.py
curl 'http://127.0.0.1:8000/api/v1/recommendations?user_id=1'
docker compose -p proga-grpc logs marketplace
docker compose -p proga-grpc down
```

Контракты компилируются при сборке каждого образа. Общий контекст сборки — `microservices/`. Сервисы общаются через DNS-имя `recommendations` в сети Compose; наружу опубликован только HTTP-порт `127.0.0.1:8000`. Healthcheck Recommendations проверяет готовность gRPC, Marketplace ожидает его состояния `healthy`.

## Файлы

| Путь | Назначение |
|---|---|
| `protos/` | Контракты сообщений, Greeter, Stats и LibraryService |
| `generate.py` | Генерация `*_pb2.py`, `*_pb2.pyi`, `*_pb2_grpc.py` |
| `practice_demo.py` | Демонстрации сериализации, совместимости, потоков, статусов и async-клиента |
| `greeter_server.py`, `greeter_client.py` | Hello World, SayHelloAgain, SayMyName, SayGoodbye |
| `wrong_type_client.py` | Намеренная ошибка типа аргумента из исходного ноутбука |
| `stats_server.py`, `library_server.py` | Три вида потоков, библиотека, метаданные, дедлайны, reflection |
| `microservices/` | Два микросервиса, общий контракт, Dockerfiles и Compose |
| `compatibility/` | Схема до добавления `exclude_ids` и запуск старого клиента |
| `tests/` | Проверки упражнений и ключевых сценариев практики |
| `requirements.txt` | Зафиксированные версии локального окружения |
| `microservices/constraints.txt` | Те же версии для сборки контейнеров |

`*_pb2*` и `.venv` не хранятся в Git: они воспроизводятся из контрактов и зависимостей. Файл `.github/workflows/grpc.yml` в корне репозитория описывает проверки Python и Docker при push/PR. После изменения `.proto` выполните `python generate.py` и перезапустите процессы.
