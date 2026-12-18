"""Проверки упражнений и ключевых сценариев исходной практики."""
from concurrent import futures

import grpc
import pytest
from fastapi.testclient import TestClient

import encoding_demo_pb2 as ed
import helloworld_pb2 as hw
import helloworld_pb2_grpc as hwg
import greeter_server
import library_server
import stats_server
import stats_pb2 as stats
import stats_pb2_grpc as statsg
from evolution.v1 import user_pb2 as v1
from evolution.v2 import user_pb2 as v2
from library.v1 import library_pb2 as lib
from library.v1 import library_service_pb2 as ls
from library.v1 import library_service_pb2_grpc as lsg


def test_varint_300():
    # Ключ поля 1: (1<<3)|0 = 08; 300 = 44 + 2*128 → ac 02.
    assert ed.Demo(a=300).SerializeToString() == bytes.fromhex("08 ac 02")


def test_unknown_field_survives_old_client():
    new = v2.User(id=1, name="Ann", email="ann@example.com")
    old = v1.User.FromString(new.SerializeToString())
    assert old.name == "Ann"
    assert v2.User.FromString(old.SerializeToString()).email == new.email


def test_optional_and_oneof():
    author = lib.Author()
    assert not author.HasField("birth_year")
    author.birth_year = 0
    assert author.HasField("birth_year")
    book = lib.Book(isbn="123")
    book.ebook_url = "https://example.com/book"
    assert book.WhichOneof("source") == "ebook_url" and book.isbn == ""


def test_greeter_goodbye():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=2))
    hwg.add_GreeterServicer_to_server(greeter_server.Greeter(), server)
    port = server.add_insecure_port("127.0.0.1:0")
    server.start()
    try:
        with grpc.insecure_channel(f"127.0.0.1:{port}") as channel:
            stub = hwg.GreeterStub(channel)
            assert stub.SayGoodbye(hw.GoodbyeRequest(name="Ada"), timeout=2).message == "Goodbye, Ada!"
    finally:
        server.stop(None).wait()


@pytest.fixture
def library_stub():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=4))
    lsg.add_LibraryServiceServicer_to_server(library_server.LibraryService(), server)
    port = server.add_insecure_port("127.0.0.1:0")
    server.start()
    try:
        with grpc.insecure_channel(f"127.0.0.1:{port}") as channel:
            yield lsg.LibraryServiceStub(channel)
    finally:
        server.stop(None).wait()


def test_add_books_stream(library_stub):
    report = library_stub.AddBooks(iter([
        lib.Book(id=5, title="New book", genre=lib.GENRE_SCIENCE),
        lib.Book(id=6, title="Another book", genre=lib.GENRE_FICTION),
    ]), timeout=2)
    assert report.total_books == 6
    assert report.books_by_genre["GENRE_SCIENCE"] == 2
    assert library_stub.GetBook(ls.GetBookRequest(id=5), timeout=2).title == "New book"
    assert library_stub.AddBooks(iter([]), timeout=2).total_books == 6


def test_add_books_rejects_entire_invalid_stream(library_stub):
    with pytest.raises(grpc.RpcError) as exc:
        library_stub.AddBooks(iter([lib.Book(id=5, title="Valid"), lib.Book(id=-1)]), timeout=2)
    assert exc.value.code() == grpc.StatusCode.INVALID_ARGUMENT
    assert library_stub.AddBooks(iter([]), timeout=2).total_books == 4


@pytest.mark.parametrize("token,deadline,expected", [
    (False, 2, grpc.StatusCode.UNAUTHENTICATED),
    (True, 0.05, grpc.StatusCode.DEADLINE_EXCEEDED),
])
def test_library_auth_deadline(library_stub, token, deadline, expected):
    with pytest.raises(grpc.RpcError) as exc:
        library_stub.BuildReport(ls.BuildReportRequest(work_seconds=0.3), timeout=deadline,
            metadata=[("authorization", "Bearer secret-token")] if token else [])
    assert exc.value.code() == expected


def test_library_trailing_metadata(library_stub):
    book, call = library_stub.GetBook.with_call(ls.GetBookRequest(id=1),
                                              metadata=[("x-request-id", "test-42")], timeout=2)
    assert book.title == "Solaris"
    assert dict(call.trailing_metadata())["x-request-id"] == "test-42"


def test_three_stream_types():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=4))
    statsg.add_StatsServicer_to_server(stats_server.StatsServicer(), server)
    port = server.add_insecure_port("127.0.0.1:0")
    server.start()
    try:
        with grpc.insecure_channel(f"127.0.0.1:{port}") as channel:
            stub = statsg.StatsStub(channel)
            assert [v.value for v in stub.Countdown(stats.CountdownRequest(start=2), timeout=2)] == [2, 1, 0]
            reply = stub.Sum(iter(stats.Number(value=v) for v in [1, 2, 3]), timeout=2)
            assert (reply.total, reply.count) == (6, 3)
            assert [v.average for v in stub.RunningAverage(
                iter(stats.Number(value=v) for v in [10, 20, 30]), timeout=2)] == [10, 15, 20]
    finally:
        server.stop(None).wait()


def test_marketplace_maps_invalid_argument_to_400(monkeypatch):
    import marketplace
    import recommendations_pb2_grpc as rg

    class RejectingService(rg.RecommendationsServicer):
        def Recommend(self, request, context):
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid test user")

    server = grpc.server(futures.ThreadPoolExecutor(max_workers=2))
    rg.add_RecommendationsServicer_to_server(RejectingService(), server)
    port = server.add_insecure_port("127.0.0.1:0")
    monkeypatch.setattr(marketplace, "RECOMMENDATIONS_HOST", "127.0.0.1")
    monkeypatch.setattr(marketplace, "RECOMMENDATIONS_PORT", str(port))
    server.start()
    try:
        with TestClient(marketplace.app) as client:
            response = client.get("/api/v1/recommendations", params={"user_id": 1})
            assert response.status_code == 400
            assert response.json() == {"detail": "invalid test user"}
    finally:
        server.stop(None).wait()
