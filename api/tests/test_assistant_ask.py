"""Scripted chat answers stay on the seven-question menu and reject spam."""

from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.exceptions import BadRequestError, TooManyRequestsError
from app.main import create_app
from app.services.assistant_answer import answer_question
from app.services.assistant_limits import admit, reset_limits
from app.services import assistant_limits


DEVICE = "11111111-1111-4111-8111-111111111111"


def _labels(suggestions: list[dict[str, str]]) -> list[str]:
    return [item["label"] for item in suggestions]


def test_menu_answers_event_order_track_and_challenge():
    event, event_menu = answer_question("Cách tham gia sự kiện giảm giá")
    assert event[0].href == "/sukien"
    assert "Chống đẩy giảm giá" not in event[0].body
    assert "Plank đủ 1 phút giảm 10%" in event[0].body
    assert _labels(event_menu) == [
        "1. Cách tham gia sự kiện giảm giá",
        "2. Cách đặt hàng",
        "3. Cách tra cứu đơn hàng",
        "4. Cách tạo lịch thử thách 100 ngày",
    ]

    order, _ = answer_question("Cách đặt hàng")
    assert order[0].kind == "guide"
    assert order[0].href == "/mua-dung-cu#danh-sach-san-pham"
    assert "Thêm vào giỏ" in order[0].body
    assert "Tiếp tục" in order[0].body
    assert "TAPTOT-" in order[0].body

    track, _ = answer_question("Cách tra cứu đơn hàng")
    assert "TAPTOT-" in track[0].body
    assert track[0].action == "order_track"

    challenge, _ = answer_question("Cách tạo lịch thử thách 100 ngày")
    assert challenge[0].href == "/batdau"
    assert challenge[0].body.index("TT-") < challenge[0].body.index("4 bài kiểm tra")
    assert "kho thực phẩm" in challenge[0].body

    retired, _ = answer_question("Cách dùng dây kháng lực")
    assert retired[0].kind == "empty"


def test_off_menu_returns_the_question_menu():
    hits, menu = answer_question("ức gà bao nhiêu đạm")
    assert hits[0].kind == "empty"
    assert hits[0].body == "Bạn cần hỏi gì?"
    assert "kcal" not in hits[0].body
    assert _labels(menu) == [
        "1. Cách tham gia sự kiện giảm giá",
        "2. Cách đặt hàng",
        "3. Cách tra cứu đơn hàng",
        "4. Cách tạo lịch thử thách 100 ngày",
    ]

    moves, _ = answer_question("hít đất")
    assert moves[0].kind == "empty"
    article, _ = answer_question("deload là gì")
    assert article[0].kind == "empty"


def test_saved_faqs_replace_the_scripted_menu():
    guides = [
        {
            "question": "Câu mới",
            "answer": "Trả lời mới",
            "href": "/batdau",
            "show_in_chat": True,
            "action": None,
            "sort_order": 2,
            "title": "",
        },
        {
            "question": "Nếu muốn xem lại lịch thì phải làm sao?",
            "answer": "Dùng mã được cấp, điền vào taptot.vn/lich/TT-XXXX-XXXX.",
            "href": None,
            "show_in_chat": False,
            "action": None,
            "sort_order": 1,
            "title": "",
        },
    ]
    hits, menu = answer_question("Câu mới", guides)
    assert hits[0].body == "Trả lời mới"
    assert hits[0].href == "/batdau"
    assert _labels(menu) == ["1. Câu mới"]
    hidden, hidden_menu = answer_question("Nếu muốn xem lại lịch thì phải làm sao?", guides)
    assert hidden[0].kind == "empty"
    assert _labels(hidden_menu) == ["1. Câu mới"]


def test_chat_device_and_gap_caps(monkeypatch):
    reset_limits()
    monkeypatch.setattr(assistant_limits, "MIN_GAP_SECONDS", 0)
    chat = str(uuid4())
    assert admit(DEVICE, "203.0.113.8", chat, "ức gà") == 19
    try:
        admit(DEVICE, "203.0.113.8", chat, "ức gà")
        raised = False
    except BadRequestError as exc:
        raised = exc.code == "assistant_repeat"
    assert raised

    for index in range(18):
        admit(DEVICE, "203.0.113.8", chat, f"câu {index}")
    assert admit(DEVICE, "203.0.113.8", chat, "câu chốt") == 0
    try:
        admit(DEVICE, "203.0.113.8", chat, "câu thêm")
        blocked = False
    except TooManyRequestsError as exc:
        blocked = exc.code == "assistant_chat_full"
    assert blocked

    reset_limits()
    monkeypatch.setattr(assistant_limits, "MIN_GAP_SECONDS", 0)
    for index in range(30):
        admit(DEVICE, "203.0.113.9", str(uuid4()), f"máy {index}")
    try:
        admit(DEVICE, "203.0.113.9", str(uuid4()), "máy thêm")
        device_blocked = False
    except TooManyRequestsError as exc:
        device_blocked = exc.code == "assistant_device_limit"
    assert device_blocked

    monkeypatch.setattr(assistant_limits, "MIN_GAP_SECONDS", 5)
    reset_limits()
    gap_chat = str(uuid4())
    admit(DEVICE, "203.0.113.10", gap_chat, "câu một")
    try:
        admit(DEVICE, "203.0.113.10", gap_chat, "câu hai")
        gap_blocked = False
    except TooManyRequestsError as exc:
        gap_blocked = exc.code == "assistant_gap"
    assert gap_blocked
    reset_limits()


def test_ask_route_requires_device():
    reset_limits()
    client = TestClient(create_app())
    missing = client.post("/api/v1/assistant/ask", json={"chat_id": str(uuid4()), "text": "ức gà"})
    assert missing.status_code == 400
    assert missing.json()["code"] == "device_id_invalid"

    ok = client.post(
        "/api/v1/assistant/ask",
        json={"chat_id": str(uuid4()), "text": "Cách đặt hàng"},
        headers={"X-Device-Id": DEVICE},
    )
    assert ok.status_code == 200
    body = ok.json()
    assert body["hits"][0]["kind"] == "guide"
    assert body["hits"][0]["href"] == "/mua-dung-cu#danh-sach-san-pham"
    assert "TAPTOT-" in body["hits"][0]["body"]
    assert len(body["suggestions"]) == 4
    assert body["remaining_in_chat"] == 19
    reset_limits()
