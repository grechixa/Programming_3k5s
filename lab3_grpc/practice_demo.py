"""Воспроизводимые демонстрации частей 1–5 исходного ноутбука."""

import os, sys, time, subprocess
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
sys.path.insert(0, str(Path.cwd()))
processes = []
servers = []
try:
    print("\n--- Ячейка 9 ---", flush=True)
    from datetime import datetime, timezone
    
    from library.v1 import library_pb2
    
    book = library_pb2.Book(id=1, title="Solaris", genre=library_pb2.GENRE_FICTION)
    book.authors.add(name="Stanisław Lem", birth_year=1921)
    book.attributes["language"] = "pl"
    book.attributes["publisher"] = "MON"
    book.published_at.FromDatetime(datetime(1961, 1, 1, tzinfo=timezone.utc))
    book.isbn = "978-0-15-602760-1"
    
    print(book)   # текстовое представление для отладки
    
    print("\n--- Ячейка 11 ---", flush=True)
    data = book.SerializeToString()
    print(type(data).__name__, len(data), "байт")
    print(data.hex(" "))
    
    restored = library_pb2.Book.FromString(data)
    print("Объекты равны:", restored == book)
    print("Заголовок после разбора:", restored.title)
    
    print("\n--- Ячейка 13 ---", flush=True)
    import json
    
    from google.protobuf import json_format
    
    as_json = json_format.MessageToJson(book, indent=None)
    print(as_json)
    print()
    print("JSON:    ", len(as_json.encode()), "байт")
    print("protobuf:", len(data), "байт")
    
    # Имена полей как в .proto
    print(json_format.MessageToDict(book, preserving_proto_field_name=True)["published_at"])
    
    print("\n--- Ячейка 15 ---", flush=True)
    import timeit
    
    catalog = library_pb2.Catalog()
    for i in range(1, 1001):
        item = catalog.books.add(id=i, title=f"Book #{i}", genre=library_pb2.GENRE_SCIENCE)
        item.authors.add(name=f"Author {i % 50}", birth_year=1900 + i % 100)
        item.attributes["language"] = "en"
    
    proto_bytes = catalog.SerializeToString()
    catalog_dict = json_format.MessageToDict(catalog, preserving_proto_field_name=True)
    json_bytes = json.dumps(catalog_dict).encode()
    
    print(f"protobuf: {len(proto_bytes):>7} байт")
    print(f"JSON:     {len(json_bytes):>7} байт  (в {len(json_bytes) / len(proto_bytes):.1f} раза больше)")
    
    n = 200
    t_proto_dump = timeit.timeit(catalog.SerializeToString, number=n) / n * 1000
    t_json_dump = timeit.timeit(lambda: json.dumps(catalog_dict), number=n) / n * 1000
    t_proto_load = timeit.timeit(lambda: library_pb2.Catalog.FromString(proto_bytes), number=n) / n * 1000
    t_json_load = timeit.timeit(lambda: json.loads(json_bytes), number=n) / n * 1000
    print(f"\nСериализация: protobuf {t_proto_dump:.3f} мс, json {t_json_dump:.3f} мс")
    print(f"Разбор:        protobuf {t_proto_load:.3f} мс, json {t_json_load:.3f} мс")
    
    print("\n--- Ячейка 17 ---", flush=True)
    empty = library_pb2.Book()
    print(repr(empty.title), empty.id, empty.genre, list(empty.authors), dict(empty.attributes))
    print("Пустое сообщение занимает", len(empty.SerializeToString()), "байт")
    
    # Поле-сообщение отслеживает наличие всегда
    print("published_at задано?", empty.HasField("published_at"))
    
    # optional-скаляр тоже отслеживает наличие
    author = library_pb2.Author(name="Lem")
    print("birth_year задано?", author.HasField("birth_year"))
    author.birth_year = 0
    print("birth_year задано после присваивания 0?", author.HasField("birth_year"))
    
    # Обычный скаляр наличие не отслеживает
    try:
        empty.HasField("title")
    except ValueError as error:
        print("ValueError:", error)
    
    print("\n--- Ячейка 19 ---", flush=True)
    b = library_pb2.Book(title="Solaris", isbn="978-0-15-602760-1")
    print("Задано:", b.WhichOneof("source"))
    b.ebook_url = "https://example.com/solaris.epub"
    print("Задано:", b.WhichOneof("source"), "| isbn теперь:", repr(b.isbn))
    
    # Типы проверяются при присваивании
    for value in ("1", 2**70, 1.5):
        try:
            b.id = value
        except (TypeError, ValueError) as error:
            print(f"{value!r:>25} → {type(error).__name__}: {error}")
    
    # Поле-сообщение нельзя присвоить целиком
    from google.protobuf.timestamp_pb2 import Timestamp
    try:
        b.published_at = Timestamp()
    except (AttributeError, TypeError) as error:
        print(type(error).__name__ + ":", error)
    b.published_at.CopyFrom(Timestamp(seconds=0))   # так правильно
    print(b.published_at.ToDatetime())
    
    print("\n--- Ячейка 21 ---", flush=True)
    WIRE_TYPES = {0: "VARINT", 1: "I64", 2: "LEN", 5: "I32"}
    
    
    def read_varint(data: bytes, pos: int) -> tuple[int, int]:
        """Читает varint начиная с позиции pos. Возвращает (значение, новая позиция)."""
        result = shift = 0
        while True:
            byte = data[pos]
            pos += 1
            result |= (byte & 0x7F) << shift     # младшие 7 бит — полезные данные
            if not byte & 0x80:                   # старший бит 0 — последний байт числа
                return result, pos
            shift += 7
    
    
    def dump_fields(data: bytes, indent: str = "") -> None:
        """Печатает поля сообщения без знания схемы."""
        pos = 0
        while pos < len(data):
            key, pos = read_varint(data, pos)
            field_number, wire_type = key >> 3, key & 0b111
            if wire_type == 0:
                value, pos = read_varint(data, pos)
            elif wire_type == 1:
                value, pos = data[pos:pos + 8], pos + 8
            elif wire_type == 2:
                length, pos = read_varint(data, pos)
                value, pos = data[pos:pos + length], pos + length
            elif wire_type == 5:
                value, pos = data[pos:pos + 4], pos + 4
            else:
                raise ValueError(f"Неподдерживаемый wire type {wire_type}")
            print(f"{indent}поле {field_number:>2}  {WIRE_TYPES[wire_type]:<6}  {value!r}")
    
    
    dump_fields(book.SerializeToString())
    
    print("\n--- Ячейка 23 ---", flush=True)
    dump_fields(book.authors[0].SerializeToString(), indent="  ")
    
    print("\n--- Ячейка 26 ---", flush=True)
    
    import encoding_demo_pb2 as ed
    
    examples = {
        "a = 300": ed.Demo(a=300),
        "a = 150": ed.Demo(a=150),
        "b = 'testing'": ed.Demo(b="testing"),
        "negative = -1 (int32)": ed.Demo(negative=-1),
        "zigzag = -1 (sint32)": ed.Demo(zigzag=-1),
        "zigzag = 1 (sint32)": ed.Demo(zigzag=1),
        "nums = [1, 2, 300]": ed.Demo(nums=[1, 2, 300]),
    }
    for title, message in examples.items():
        raw = message.SerializeToString()
        print(f"{title:<24} {len(raw):>2} байт: {raw.hex(' ')}")
    
    print("\n--- Ячейка 30 ---", flush=True)
    
    from evolution.v1 import user_pb2 as user_v1
    from evolution.v2 import user_pb2 as user_v2
    
    # Прямая совместимость: старый код читает данные нового
    new_bytes = user_v2.User(id=1, name="Ann", email="ann@example.com").SerializeToString()
    old_view = user_v1.User.FromString(new_bytes)
    print("v1 читает данные v2:", old_view)
    print("email старому коду неизвестен, но сохранён:", old_view.SerializeToString() == new_bytes)
    print("После пересылки через старый код:", user_v2.User.FromString(old_view.SerializeToString()))
    
    # Обратная совместимость: новый код читает данные старого
    old_bytes = user_v1.User(id=2, name="Bob", nickname="bobby").SerializeToString()
    new_view = user_v2.User.FromString(old_bytes)
    print("v2 читает данные v1:", new_view, "email =", repr(new_view.email))
    
    print("\n--- Ячейка 32 ---", flush=True)
    from google.protobuf import descriptor_pb2, descriptor_pool, message_factory
    
    FieldProto = descriptor_pb2.FieldDescriptorProto
    broken_file = descriptor_pb2.FileDescriptorProto(name="broken.proto", package="broken", syntax="proto3")
    broken_message = broken_file.message_type.add(name="User")
    broken_message.field.add(name="id", number=1, type=FieldProto.TYPE_INT64, label=FieldProto.LABEL_OPTIONAL)
    broken_message.field.add(name="name", number=2, type=FieldProto.TYPE_INT32, label=FieldProto.LABEL_OPTIONAL)
    
    pool = descriptor_pool.DescriptorPool()
    pool.Add(broken_file)
    BrokenUser = message_factory.GetMessageClass(pool.FindMessageTypeByName("broken.User"))
    
    broken = BrokenUser.FromString(user_v1.User(id=3, name="Eve").SerializeToString())
    print("id =", broken.id, "| name =", broken.name)   # name == 0, ошибки нет!
    
    print("\n--- Ячейка 37 ---", flush=True)
    import helloworld_pb2_grpc
    
    print([name for name in dir(helloworld_pb2_grpc) if not name.startswith("_")])
    
    print("\n--- Ячейка 42 ---", flush=True)
    import subprocess
    import time
    
    import grpc
    
    
    def wait_for_grpc(address: str, timeout: float = 10) -> None:
        """Ждёт, пока gRPC-сервер начнёт принимать соединения."""
        with grpc.insecure_channel(address) as channel:
            grpc.channel_ready_future(channel).result(timeout=timeout)
    
    
    greeter_process = subprocess.Popen([sys.executable, "greeter_server.py"])
    wait_for_grpc("localhost:50051")
    print("Сервер запущен, PID", greeter_process.pid)
    processes.append(greeter_process)
    
    print("\n--- Ячейка 43 ---", flush=True)
    subprocess.run([sys.executable, "greeter_client.py"], check=True)
    
    print("\n--- Ячейка 49 ---", flush=True)
    print("Расширенный контракт: SayMyName и SayGoodbye")
    subprocess.run([sys.executable, "greeter_client.py"], check=True)
    
    print("\n--- Ячейка 52 ---", flush=True)
    subprocess.run([sys.executable, "wrong_type_client.py"], check=True)
    
    print("\n--- Ячейка 54 ---", flush=True)
    greeter_process.terminate()
    greeter_process.wait()
    print("Сервер остановлен, код завершения", greeter_process.returncode)
    
    print("\n--- Ячейка 60 ---", flush=True)
    import stats_pb2
    import stats_pb2_grpc
    import stats_server
    
    stats_grpc_server = stats_server.serve(port=50053)
    stats_channel = grpc.insecure_channel("localhost:50053")
    stats_stub = stats_pb2_grpc.StatsStub(stats_channel)
    print("Сервер Stats запущен")
    servers.append(stats_grpc_server)
    
    print("\n--- Ячейка 61 ---", flush=True)
    # Серверный поток: ответы приходят по мере готовности
    start = time.monotonic()
    for reply in stats_stub.Countdown(stats_pb2.CountdownRequest(start=5), timeout=10):
        print(f"{time.monotonic() - start:4.1f} с: {reply.value}")
    
    print("\n--- Ячейка 62 ---", flush=True)
    # Клиентский поток: отправляем генератор, получаем один ответ
    def numbers(values):
        for value in values:
            yield stats_pb2.Number(value=value)
    
    
    summary = stats_stub.Sum(numbers([1, 2, 3.5, 10]), timeout=5)
    print(f"Сумма {summary.total} из {summary.count} чисел")
    
    print("\n--- Ячейка 63 ---", flush=True)
    # Двунаправленный поток: отправка и получение чередуются
    def slow_numbers(values, delay=0.3):
        for value in values:
            print(f"  → отправляем {value}")
            yield stats_pb2.Number(value=value)
            time.sleep(delay)
    
    
    for reply in stats_stub.RunningAverage(slow_numbers([10, 20, 30, 40]), timeout=10):
        print(f"  ← среднее после {reply.count} чисел: {reply.average}")
    
    print("\n--- Ячейка 64 ---", flush=True)
    # Отмена потока клиентом и ошибка INVALID_ARGUMENT
    responses = stats_stub.Countdown(stats_pb2.CountdownRequest(start=20), timeout=10)
    try:
        for reply in responses:
            print(reply.value, end=" ")
            if reply.value == 17:
                responses.cancel()                  # больше не нужно
    except grpc.RpcError as error:
        print("\nВызов завершён:", error.code())
    
    try:
        list(stats_stub.Countdown(stats_pb2.CountdownRequest(start=-1), timeout=5))
    except grpc.RpcError as error:
        print("Ошибка:", error.code(), "—", error.details())
    
    print("\n--- Ячейка 65 ---", flush=True)
    stats_channel.close()
    stats_grpc_server.stop(grace=None)
    print("Сервер Stats остановлен")
    
    print("\n--- Ячейка 70 ---", flush=True)
    import library_server
    from library.v1 import library_service_pb2, library_service_pb2_grpc
    
    library_grpc_server = library_server.serve(port=50052)
    library_channel = grpc.insecure_channel("localhost:50052")
    library_stub = library_service_pb2_grpc.LibraryServiceStub(library_channel)
    print("Сервер LibraryService запущен")
    servers.append(library_grpc_server)
    
    print("\n--- Ячейка 72 ---", flush=True)
    book, call = library_stub.GetBook.with_call(
        library_service_pb2.GetBookRequest(id=1),
        metadata=[("x-request-id", "req-42")],
        timeout=2,
    )
    print(book.title, "—", book.authors[0].name)
    print("Метаданные ответа:", dict(call.trailing_metadata()))
    
    print("\n--- Ячейка 74 ---", flush=True)
    for book_id in (2, 999, 0):
        try:
            found = library_stub.GetBook(library_service_pb2.GetBookRequest(id=book_id), timeout=2)
            print(f"id={book_id}: {found.title}")
        except grpc.RpcError as error:
            print(f"id={book_id}: {error.code().name} — {error.details()}")
    
    print("\n--- Ячейка 75 ---", flush=True)
    # Серверный поток с фильтром
    for found in library_stub.ListBooks(library_service_pb2.ListBooksRequest(genre=library_pb2.GENRE_FICTION), timeout=5):
        print(found.id, found.title)
    
    print("\n--- Ячейка 77 ---", flush=True)
    auth = [("authorization", f"Bearer {library_server.API_TOKEN}")]
    scenarios = [
        ("без токена", [], 1.0, 5),
        ("короткий дедлайн", auth, 2.0, 0.5),
        ("успех", auth, 1.0, 5),
    ]
    for title, metadata, work_seconds, timeout in scenarios:
        started = time.monotonic()
        try:
            report = library_stub.BuildReport(
                library_service_pb2.BuildReportRequest(work_seconds=work_seconds),
                metadata=metadata,
                timeout=timeout,
            )
            result = f"OK: {report.total_books} книги, {dict(report.books_by_genre)}"
        except grpc.RpcError as error:
            result = f"{error.code().name} — {error.details()}"
        print(f"{title:<18} {time.monotonic() - started:4.1f} с  {result}")
    
    print("\n--- Ячейка 79 ---", flush=True)
    import asyncio
    
    
    async def fetch_many(ids: list[int]) -> None:
        async with grpc.aio.insecure_channel("localhost:50052") as channel:
            stub = library_service_pb2_grpc.LibraryServiceStub(channel)
            calls = [stub.GetBook(library_service_pb2.GetBookRequest(id=i), timeout=2) for i in ids]
            results = await asyncio.gather(*calls, return_exceptions=True)
        for book_id, result in zip(ids, results):
            if isinstance(result, grpc.aio.AioRpcError):
                print(f"id={book_id}: {result.code().name}")
            else:
                print(f"id={book_id}: {result.title}")
    
    
    asyncio.run(fetch_many([1, 2, 3, 4, 42]))
    
    print("\n--- Ячейка 81 ---", flush=True)
    library_channel.close()
    library_grpc_server.stop(grace=None)
    print("Сервер LibraryService остановлен")
finally:
    for process in processes:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=5)
    for server in servers:
        server.stop(grace=None).wait()
