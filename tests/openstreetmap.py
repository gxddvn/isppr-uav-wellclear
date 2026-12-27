"""Маленький OpenStreetMap для тестів: вигадане місто й сервер, який відповідає так само, як справжні."""

import gzip
import json
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

CENTER = (50.0, 30.0)
METRES = (71_695.7, 111_229.1)  # у градусі довготи й широти на 50°


def degrees(x, y):
    return {"lat": round(CENTER[0] + y / METRES[1], 7), "lon": round(CENTER[1] + x / METRES[0], 7)}


def way(number, *points, **tags):
    tags = {key.replace("__", ":"): value for key, value in tags.items()}
    return {"type": "way", "id": number, "geometry": [degrees(*point) for point in points], "tags": tags}


def relation(number, *members, **tags):
    """members — (роль, точки)."""
    return {
        "type": "relation",
        "id": number,
        "members": [
            {"type": "way", "ref": 0, "role": role, "geometry": [degrees(*point) for point in points]}
            for role, points in members
        ],
        "tags": {key.replace("__", ":"): value for key, value in tags.items()},
    }


def box(west, south, east, north):
    return ((west, south), (east, south), (east, north), (west, north), (west, south))


def district(number, name, *corners, level="9", **tags):
    return relation(number, ("outer", box(*corners)), boundary="administrative", admin_level=level, name=name, **tags)


# Місто 2 × 2 км, поділене на два райони; у лівого дірка, у якій лежить частина правого
TOWN = [
    relation(
        7,
        ("outer", ((-1000, -1000), (1000, -1000), (1000, 1000))),
        ("outer", ((-1000, -1000), (-1000, 1000), (1000, 1000))),  # у зворотному напрямку
        boundary="administrative",
        admin_level="8",
        name="Town",
        name__uk="Містечко",
        name__en="Town",
    ),
    way(11, (-900, 0), (0, 0), (900, 100), highway="primary", name="Головна"),
    way(12, (900, 100), (900, 900), highway="primary", name="Головна"),
    way(13, (0, 0), (0, 500), highway="residential_link"),
    way(14, (0, -900), (0, 0), railway="rail"),
    way(15, (-900, -900), (900, -900), waterway="river", name="Річка"),
    way(21, (-900, 0), (0, 0), waterway="river", tunnel="culvert", name="Річка в трубі"),
    way(16, *box(100, 100, 120, 130), building="yes"),
    way(17, *box(200, 100, 220, 130), building="no"),
    way(18, *box(-500, 300, -300, 600), leisure="park", name="Сквер"),
    relation(19, ("outer", box(300, 300, 700, 700)), ("inner", box(400, 400, 500, 500)), natural="water", name="Озеро"),
    way(20, *box(-900, -800, -700, -600), landuse="forest"),
    relation(
        31,
        ("outer", box(-1000, -1000, 0, 1000)),
        ("inner", box(-800, -200, -600, 0)),
        boundary="administrative",
        admin_level="9",
        name="Лівий",
        name__en="Left",
    ),
    relation(
        32,
        ("outer", box(0, -1000, 1000, 1000)),
        ("outer", box(-800, -200, -600, 0)),
        boundary="administrative",
        admin_level="9",
        name="Правий",
    ),
    district(33, "Сусіднє місто", 1000, -1000, 3000, 1000, level="9"),
    district(34, "Квартал", 0, 0, 100, 100, level="10"),
    district(35, "Громада", -5000, -5000, 5000, 5000, level="7"),
]


def map_text(elements, remark=None):
    """Так відповідає Overpass: помилка стоїть після об'єктів."""
    body = {"version": 0.6, "generator": "Overpass API", "elements": elements}
    return json.dumps(body | ({"remark": remark} if remark else {}), ensure_ascii=False, indent=2).encode()


def found_text(*names):
    """Так відповідає Photon. Перше місце — те, чия карта в TOWN, решта його однофамільці."""
    places = [
        {"osm_type": "R", "osm_id": 7 + index, "osm_value": "town", "name": name, "state": region, "country": "Україна"}
        for index, (name, region) in enumerate(names)
    ]
    point = {"type": "Point", "coordinates": [CENTER[1], CENTER[0]]}
    features = [{"type": "Feature", "geometry": point, "properties": place} for place in places]
    return json.dumps({"features": features}, ensure_ascii=False).encode()


class Server:
    def __init__(self, address: str) -> None:
        self.address = address
        self.status = 200
        self.body = b""
        self.found = b""  # відповідь на пошук, якщо вона інша
        self.packed = True
        self.plain_first = 0  # стільки перших відповідей не стискати
        self.busy_second = False  # на другий запит сказати, що їх забагато
        self.cut = False  # обірвати посередині
        self.hold = threading.Event()  # поки не встановлено, відповідь чекає
        self.hold.set()
        self.asked: list[dict[str, list[str]]] = []
        self.headers: list[dict[str, str]] = []


@contextmanager
def service() -> Iterator[Server]:
    class Handler(BaseHTTPRequestHandler):
        def answer(self, fields: str) -> None:
            server.asked.append(parse_qs(fields))
            server.headers.append(dict(self.headers))
            server.hold.wait(10)
            packed = server.packed and len(server.asked) > server.plain_first
            text = (server.found if self.command == "GET" else b"") or server.body
            body = gzip.compress(text) if packed else text
            self.send_response(429 if server.busy_second and len(server.asked) == 2 else server.status)
            self.send_header("Content-Length", str(len(body)))
            if packed:
                self.send_header("Content-Encoding", "gzip")
            self.end_headers()
            self.wfile.write(body[: len(body) // 2] if server.cut else body)

        def do_GET(self) -> None:
            self.answer(urlsplit(self.path).query)

        def do_POST(self) -> None:
            self.answer(self.rfile.read(int(self.headers["Content-Length"])).decode())

        def log_message(self, *args: object) -> None:
            pass

    http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    http.daemon_threads = True
    server = Server(f"http://127.0.0.1:{http.server_port}/")
    threading.Thread(target=http.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
    try:
        yield server
    finally:
        server.hold.set()
        http.shutdown()
        http.server_close()
