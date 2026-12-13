from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from typing import Any
from urllib.parse import parse_qs, urlparse

from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError
from app.models.entities import SitePageMedia

DEFAULT_YOUTUBE_ID = "EngW7tLk6R8"
DEFAULT_FOOTER_LINKS = {
    "footer_phone_href": "tel:+817091335675",
    "footer_email_href": "mailto:tai.tran@taptot.vn",
    "footer_facebook_href": "https://www.facebook.com/share/14xLa5cSdRM/?mibextid=wwXIfr",
    "footer_tiktok_href": "https://www.tiktok.com/@taptot.vn",
}
DEFAULT_IMAGES = {
    "service_lo_trinh_image_url": "/home-lo-trinh.jpg",
    "service_dung_cu_image_url": "/home-dung-cu.jpg",
    "service_hlv_image_url": "/home-hlv.jpg",
    "about_hero_image_url": "/hero-gym.jpg",
    "about_founder_image_url": "/tran-tai.jpg",
    "about_trainer_image_url": "",
    "contact_trainer_image_url": "/hlv-nguyen-van-tien.jpg",
}

SUCCESS_STORY_COUNT = 7
DEFAULT_SUCCESS_LOGO = "/brand/taptot-logo-vuong.png"
_STORY_PHOTOS = ("/brand/taptot-bia-vuong.png", "/brand/taptot-logo-vuong.png")
_SAMPLE_PEOPLE = (
    ("Lan Phương", "Nhân viên văn phòng", "Lịch vừa sức nên tôi đi hết 100 ngày."),
    ("Minh Khoa", "Kỹ sư", "Tập ở nhà vẫn thấy người chắc hơn từng tuần."),
    ("Hà My", "Giáo viên", "Vẫn ăn món quen mà cân nặng giảm đều."),
    ("Quốc Bảo", "Tài xế", "Đau lưng đỡ hẳn sau khi tập đúng cách."),
    ("Thu Trang", "Mẹ bỉm sữa", "Mỗi buổi khoảng 30 phút, tôi vẫn theo được."),
    ("Đức Anh", "Sinh viên", "Nhìn nhật ký mới thấy mình tiến bộ rõ."),
    ("Ngọc Anh", "Chủ quán", "Không cần phòng gym vẫn hoàn thành lịch."),
)

DEFAULT_PAGE_HEADERS: dict[str, dict[str, str]] = {
    "home": {
        "title": "mang thói quen sống lành mạnh đến cho bạn.",
        "subtitle": "Vì sức khỏe cộng đồng, TAPTOT cung cấp dịch vụ giúp bạn sống khỏe hơn mỗi ngày.",
        "image_url": "",
    },
    "about": {
        "title": "TẬP TỐT • ĂN TỐT • SỐNG TỐT",
        "subtitle": "Mang lối sống lành mạnh đến cho bạn.",
        "image_url": "",
    },
    "shop": {"title": "DỤNG CỤ", "subtitle": "", "image_url": ""},
    "events": {"title": "SỰ KIỆN", "subtitle": "", "image_url": ""},
    "challenge": {"title": "THỬ THÁCH 100 NGÀY", "subtitle": "", "image_url": ""},
    "start": {"title": "Bắt đầu", "subtitle": "", "image_url": ""},
    "foods": {
        "title": "Kho thực phẩm Việt",
        "subtitle": "Công thức và mẹo nấu từ kho thực phẩm TAPTOT chỉ mang tính tham khảo. Không thay thế tư vấn dinh dưỡng hay y tế.",
        "image_url": "",
    },
    "cooking": {
        "title": "Cách nấu món ăn ngon",
        "subtitle": "Ảnh, công thức và mẹo nấu từ kho thực phẩm TAPTOT chỉ mang tính tham khảo. Không thay thế tư vấn dinh dưỡng hay y tế.",
        "image_url": "",
    },
    "exercises": {
        "title": "Kho bài tập",
        "subtitle": "Mọi video hướng dẫn trên kho bài tập của TAPTOT chỉ nhằm mục đích chia sẻ, hỗ trợ người xem nhằm nâng cao sức khỏe cộng đồng.",
        "image_url": "",
    },
    "knowledge": {
        "title": "Kho kiến thức",
        "subtitle": "Mọi thông tin, bài viết trên kho kiến thức của TAPTOT chỉ nhằm mục đích chia sẻ kiến thức, tham khảo và nâng cao sức khỏe cộng đồng.",
        "image_url": "",
    },
    "calories": {"title": "TÍNH CALO", "subtitle": "", "image_url": ""},
    "feedback": {"title": "GÓP Ý", "subtitle": "", "image_url": ""},
    "faq": {"title": "CÂU HỎI THƯỜNG GẶP", "subtitle": "", "image_url": ""},
    "contact": {"title": "LIÊN HỆ", "subtitle": "", "image_url": ""},
}

_YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_ID_IN_PATH = re.compile(r"(?:embed|shorts|live)/([A-Za-z0-9_-]{11})")


def parse_youtube_id(raw: str | None) -> str:
    text = (raw or "").strip()
    if not text:
        raise BadRequestError("Thiếu link YouTube")
    if _YOUTUBE_ID_RE.fullmatch(text):
        return text
    parsed = urlparse(text)
    host = (parsed.netloc or "").lower().replace("www.", "")
    query = parse_qs(parsed.query)
    vid = (query.get("v") or [None])[0]
    if vid and _YOUTUBE_ID_RE.fullmatch(vid):
        return vid
    if host in {"youtu.be", "youtube.com", "youtube-nocookie.com", "m.youtube.com"}:
        path = parsed.path or ""
        if host == "youtu.be":
            slug = path.strip("/").split("/")[0]
            if _YOUTUBE_ID_RE.fullmatch(slug):
                return slug
        match = _ID_IN_PATH.search(path)
        if match:
            return match.group(1)
    raise BadRequestError("Link YouTube không hợp lệ")


def _now() -> datetime:
    return datetime.now(UTC)


def _blank_story() -> dict[str, str]:
    return {"image_url": "", "logo_url": "", "name": "", "occupation": "", "quote": ""}


def default_success_stories() -> list[dict[str, str]]:
    return [
        {
            "image_url": _STORY_PHOTOS[i % len(_STORY_PHOTOS)],
            "logo_url": DEFAULT_SUCCESS_LOGO,
            "name": name,
            "occupation": occupation,
            "quote": quote,
        }
        for i, (name, occupation, quote) in enumerate(_SAMPLE_PEOPLE)
    ]


def normalize_success_stories(raw: Any, *, fill_when_missing: bool) -> list[dict[str, str]]:
    if not isinstance(raw, list):
        return default_success_stories() if fill_when_missing else []
    stories: list[dict[str, str]] = []
    for item in raw[:SUCCESS_STORY_COUNT]:
        src = item if isinstance(item, dict) else {}
        stories.append(
            {
                "image_url": str(src.get("image_url") or "").strip()[:500],
                "logo_url": str(src.get("logo_url") or "").strip()[:500],
                "name": str(src.get("name") or "").strip()[:80],
                "occupation": str(src.get("occupation") or "").strip()[:80],
                "quote": str(src.get("quote") or "").strip()[:280],
            }
        )
    if fill_when_missing:
        while len(stories) < SUCCESS_STORY_COUNT:
            stories.append(_blank_story())
    return stories


def _with_sample_copy(stories: list[dict[str, str]]) -> list[dict[str, str]]:
    if any(story["name"] or story["occupation"] or story["quote"] for story in stories):
        return stories
    samples = default_success_stories()
    for story, sample in zip(stories, samples):
        if story["image_url"]:
            sample["image_url"] = story["image_url"]
        if story["logo_url"]:
            sample["logo_url"] = story["logo_url"]
    return samples


def _stored_stories(row: SitePageMedia | None) -> list[dict[str, str]]:
    if row is None or not (row.success_stories or "").strip():
        return default_success_stories()
    try:
        parsed = json.loads(row.success_stories or "")
    except json.JSONDecodeError:
        return default_success_stories()
    return _with_sample_copy(normalize_success_stories(parsed, fill_when_missing=True))


def normalize_trade_notice_url(raw: str | None) -> str:
    """Empty clears the badge. http(s)://online.gov.vn/... is stored as https."""
    text = (raw or "").strip()
    if not text:
        return ""
    parsed = urlparse(text)
    host = (parsed.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    if parsed.scheme not in {"http", "https"} or host != "online.gov.vn":
        raise BadRequestError("Chỉ nhận link https://online.gov.vn/…")
    path = parsed.path or "/"
    if not path.startswith("/"):
        path = "/" + path
    query = f"?{parsed.query}" if parsed.query else ""
    return f"https://online.gov.vn{path}{query}"


def normalize_footer_href(raw: str | None) -> str:
    """Empty restores the built-in contact link. http(s), mailto and tel are kept."""
    text = (raw or "").strip()
    if not text:
        return ""
    if len(text) > 500:
        raise BadRequestError("Link tối đa 500 ký tự")
    parsed = urlparse(text)
    scheme = (parsed.scheme or "").lower()
    if scheme in {"http", "https"}:
        if not parsed.netloc:
            raise BadRequestError("Link không hợp lệ")
        return text
    if scheme == "mailto" and parsed.path:
        return text
    if scheme == "tel" and parsed.path:
        return text
    raise BadRequestError("Chỉ nhận link http(s), mailto: hoặc tel:")


def _parse_page_headers(raw: str | None) -> dict[str, dict[str, str]]:
    if not (raw or "").strip():
        return {}
    try:
        parsed = json.loads(raw or "")
    except json.JSONDecodeError:
        return {}
    if not isinstance(parsed, dict):
        return {}
    stored: dict[str, dict[str, str]] = {}
    for key in DEFAULT_PAGE_HEADERS:
        item = parsed.get(key)
        if not isinstance(item, dict):
            continue
        stored[key] = {
            "title": str(item.get("title") or "").strip()[:200],
            "subtitle": str(item.get("subtitle") or "").strip()[:500],
            "image_url": str(item.get("image_url") or "").strip()[:500],
        }
    return stored


def public_page_headers(stored: dict[str, dict[str, str]], about_image: str) -> dict[str, dict[str, str]]:
    headers: dict[str, dict[str, str]] = {}
    for key, default in DEFAULT_PAGE_HEADERS.items():
        src = stored.get(key) or {}
        image = src.get("image_url") or ""
        if key == "about":
            image = about_image
        headers[key] = {
            "title": src.get("title") or default["title"],
            "subtitle": src.get("subtitle") or default["subtitle"],
            "image_url": image,
        }
    return headers


def merge_page_headers(stored: dict[str, dict[str, str]], raw: Any) -> dict[str, dict[str, str]]:
    merged = {key: dict(value) for key, value in stored.items()}
    if not isinstance(raw, dict):
        return merged
    for key, item in raw.items():
        if key not in DEFAULT_PAGE_HEADERS or not isinstance(item, dict):
            continue
        prev = merged.get(key) or {"title": "", "subtitle": "", "image_url": ""}
        merged[key] = {
            "title": str(item.get("title") or "").strip()[:200] if item.get("title") is not None else prev["title"],
            "subtitle": str(item.get("subtitle") or "").strip()[:500] if item.get("subtitle") is not None else prev["subtitle"],
            "image_url": str(item.get("image_url") or "").strip()[:500] if item.get("image_url") is not None else prev["image_url"],
        }
    return merged


_COPY_LIMIT = 1000

DEFAULT_SITE_COPY: dict[str, Any] = {
    "home": {
        "offer_title": "Nhận lịch tập 100 ngày thử thách thay đổi bản thân trị giá 999k miễn phí",
        "offer_primary": "Xem dụng cụ và nhận lịch tập",
        "offer_badge": "Sự kiện đặc biệt",
        "offer_blurb": "Thử sức với thử thách Plank để nhận ưu đãi giảm giá khi mua dụng cụ.",
        "offer_secondary": "Thử sức ngay",
        "steps": [
            {
                "title": "Lộ trình",
                "description": "TAPTOT cung cấp kiến thức, lộ trình lịch tập và chế độ ăn linh hoạt phù hợp cho người mới từ con số 0.",
                "cta": "Xem lộ trình",
            },
            {
                "title": "Dụng cụ",
                "description": "Dụng cụ của TAPTOT giúp buổi tập của bạn hiệu quả và đa dạng hơn.",
                "cta": "Mua dụng cụ",
            },
            {
                "title": "Huấn luyện viên",
                "description": "TAPTOT kết hợp cùng HLV chuyên nghiệp hỗ trợ bạn tiến tới những mục tiêu cao hơn, không chỉ đơn giản là khỏe hơn, đẹp hơn.",
                "cta": "Liên hệ HLV",
            },
        ],
        "why": [
            {
                "title": "Ăn món quen",
                "description": "Kho thực đơn đa dạng vùng miền trên khắp cả nước cho bạn lựa chọn.",
                "cta": "Xem kho thực phẩm",
            },
            {
                "title": "Vừa sức người mới",
                "description": "Cung cấp các bài tập tiên lợi đa dạng độ khó và ở mọi địa điểm giúp bạn linh hoạt tập luyện.",
                "cta": "Xem kho bài tập",
            },
            {
                "title": "Hiểu vì sao",
                "description": "Cung cấp kho kiến thức miễn phí để bạn có thể tự bắt đầu từ con số 0.",
                "cta": "Xem kho kiến thức",
            },
        ],
        "closing_title": "Chọn dụng cụ và bắt đầu với",
        "closing_cta": "Xem dụng cụ và nhận lịch tập",
    },
    "about": {
        "sections": [
            {
                "title": "Điều TAPTOT thấy",
                "body": "Việt Nam hiện nay thuộc top 10 quốc gia có tỷ lệ người dân ít vận động nhất thế giới, trong đó gần 9/10 thanh thiếu niên chưa đạt mức vận động thể chất theo khuyến nghị của Tổ chức Y tế Thế giới (WHO).",
            },
            {
                "title": "Điều TAPTOT tin",
                "body": "TAPTOT chắc rằng đây không phải vì chúng ta lười, mà vì chưa biết bắt đầu từ đâu, như thế nào. Vận động chia thành rất nhiều mảng nhỏ. Tự tìm hiểu mà không có lộ trình và mục tiêu — không chỉ trong tập luyện — khiến chúng ta khó duy trì và nhanh nhàm chán.",
            },
            {
                "title": "Cách TAPTOT làm",
                "body": "Vì vậy TAPTOT quyết định xây dựng một nền tảng giúp mọi người bắt đầu một hành trình của riêng mình để rèn luyện sức khỏe, thay đổi lối sống một cách nhanh chóng, đơn giản hơn.",
            },
            {"title": "TAPTOT gồm những ai", "body": ""},
        ],
        "people": [
            {
                "role": "Lập trình viên",
                "name": "Trần Tài",
                "bio": "Kiến thức rải rác, khó tìm được nguồn phù hợp cho người mới.",
            },
            {
                "role": "Huấn luyện viên",
                "name": "Nguyễn Văn A",
                "bio": "Người mới dễ bỏ cuộc vì không biết nên bắt đầu như nào.",
            },
        ],
    },
    "contact": {
        "kicker": "HLV đồng hành",
        "name": "Nguyễn Văn A",
        "role": "Kết hợp với TAPTOT",
        "bio": "Với kinh nghiệm hơn 10 năm tập luyện thi đấu và huấn luyện cho hàng trăm học viên cải thiện hình thể và sức khỏe. Tôi mong muốn góp sức vào hành trình đạt được mục tiêu của bạn.",
    },
    "shop": {
        "guide_title": "Hướng dẫn tạo lịch tập 100 ngày khi sử dụng dụng cụ của",
        "video_caption": "Cách tạo lịch khi nhận dụng cụ của",
        "catalog_title": "Chọn dụng cụ phù hợp",
        "steps": [
            {
                "title": "Tham gia sự kiện nhận ưu đãi giảm giá",
                "description": "Thực hiện plank để nhận ưu đãi",
                "cta": "Thử sức",
            },
            {
                "title": "Chọn dụng cụ",
                "description": "Chọn món phù hợp với cách bạn muốn tập.",
                "cta": "Chọn ngay",
            },
            {
                "title": "Nhận mã tạo lịch tập",
                "description": "Mỗi sản phẩm được giao kèm một mã TAPTOT.",
                "cta": "Nhập / Quét mã",
            },
        ],
    },
    "events": {
        "cards": [
            {
                "title": "Đã kết thúc",
                "summary": "Sự kiện này không còn mở.",
                "reward": "",
                "visible": False,
            },
            {
                "title": "Plank giảm giá",
                "summary": "Giữ plank đủ 1 phút để nhận ưu đãi cố định khi mua dụng cụ.",
                "reward": "Giảm 10%",
                "visible": True,
            },
        ],
        "pushup": {
            "heading": "Quy tắc sự kiện:",
            "prep": "Sự kiện này không còn mở.",
            "idle": "Nếu TAPTOT nhận diện bạn không làm gì trong 10 giây thì thử thách sẽ tự động kết thúc.",
            "start": "Để bắt đầu bạn hãy nhấp chuột vào nút 「Bật camera」 bên dưới.",
            "camera_title": "Cách đặt camera:",
            "camera": [
                "Đặt điện thoại hoặc máy tính ngang, tựa tường hoặc giá, cách người 2–3 mét.",
                "Máy nhìn nghiêng bên hông.",
                "Toàn thân từ đầu đến chân nằm trong khung. Bật đèn phòng.",
            ],
        },
        "plank": {
            "heading": "Quy tắc sự kiện:",
            "prep": "Bạn có 15 giây để chuẩn bị và 1 phút để giữ plank.",
            "form": "Không cần đúng form liên tục. Vỡ form không quá 5 giây thì đồng hồ 1 phút vẫn chạy. Giữ đủ 1 phút là hoàn thành. Vỡ form quá 5 giây thì thử thách thất bại.",
            "start": "Để bắt đầu bạn hãy nhấp chuột vào nút 「Bật camera」 bên dưới.",
            "camera_title": "Cách đặt camera:",
            "camera": [
                "Đặt điện thoại hoặc máy tính ngang, tựa tường hoặc giá, cách người 2–3 mét.",
                "Máy nhìn nghiêng bên hông khi bạn giữ plank.",
                "Toàn thân từ đầu đến chân nằm trong khung. Bật đèn phòng.",
                "Khuỷu hoặc tay thẳng, thân từ đầu đến gót thẳng, hông không võng và không nhô.",
            ],
        },
    },
    "challenge": {
        "why_title": "Vì sao 100 ngày?",
        "why_body": "Vì 100 ngày là thời gian đủ dài để bạn tạo dựng thói quen lành mạnh và cũng là khoảng thời gian đủ để bạn thấy cơ thể thay đổi thành một phiên bản tốt hơn.",
        "phases_heading": "Thử thách gồm những gì",
        "phases": [
            {"weeks": "Tuần 1–4", "title": "Làm quen & dựng nền", "description": "Tập vừa sức, quen nhịp sống mới."},
            {
                "weeks": "Tuần 5–8",
                "title": "Tăng dần độ khó",
                "description": "Tăng dần cường độ, bước vào giai đoạn thay đổi rõ rệt.",
            },
            {
                "weeks": "Tuần 9–14",
                "title": "Củng cố thói quen",
                "description": "Giữ nhịp dài hạn, kết thúc thử thách vững vàng.",
            },
        ],
        "benefits_heading": "Bạn nhận được gì",
        "benefits": [
            {
                "title": "Lịch tập phù hợp thời gian biểu",
                "description": "Lịch tập cá nhân hóa với thời gian biểu của bạn, có video hướng dẫn tập và đi kèm giải thích dễ hiểu giúp bạn nhanh chóng làm quen.",
            },
            {
                "title": "Lịch ăn phù hợp sở thích",
                "description": "Ăn chế độ nhưng không hề gò bó, bạn có thể chọn món ăn mình muốn ăn nhưng vẫn đạt được mục tiêu thay đổi vóc dáng.",
            },
        ],
        "who_heading": "Ai hợp với thử thách này?",
        "who": [
            "Muốn thay đổi vóc dáng bản thân nhưng chưa biết bắt đầu từ đâu.",
            "Muốn dáng đẹp nhưng vẫn muốn ăn linh hoạt, chế độ ăn không quá khắt khe.",
            "Muốn có một lịch trình rõ ràng phù hợp với địa điểm, mục tiêu và thời gian biểu cá nhân.",
        ],
    },
    "nav": {
        "start": "Bắt đầu",
        "about": "Về TAPTOT",
        "shop": "Dụng cụ",
        "explore": "Khám phá",
        "explore_exercises": "Kho bài tập",
        "explore_foods": "Kho thực phẩm",
        "explore_knowledge": "Kho kiến thức",
        "community": "Cộng đồng",
        "community_trainer": "Huấn luyện viên",
        "community_events": "Sự kiện",
        "community_challenge": "Thử thách 100 ngày",
        "community_calories": "Máy tính calo",
        "community_feedback": "Góp ý",
        "community_faq": "Câu hỏi thường gặp",
    },
    "footer": {
        "phone": "SĐT: +81 70 9133 5675",
        "email": "Email: tai.tran@taptot.vn",
        "facebook": "Facebook: Taptot.vn",
        "tiktok": "TikTok: @taptot.vn",
    },
}


def _parse_site_copy(raw: str | None) -> dict[str, Any]:
    if not (raw or "").strip():
        return {}
    try:
        parsed = json.loads(raw or "")
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _clip_copy(value: Any) -> str:
    return str(value or "").strip()[:_COPY_LIMIT]


def _merge_copy(default: Any, stored: Any, raw: Any, raw_present: bool) -> Any:
    if isinstance(default, bool):
        if raw_present and isinstance(raw, bool):
            return raw
        return stored if isinstance(stored, bool) else default
    if isinstance(default, str):
        if not raw_present:
            return stored if isinstance(stored, str) else ""
        return _clip_copy(raw)
    if isinstance(default, list):
        src_stored = stored if isinstance(stored, list) else []
        src_raw = raw if isinstance(raw, list) else None
        merged = []
        for index, item in enumerate(default):
            prev = src_stored[index] if index < len(src_stored) else None
            if src_raw is None:
                merged.append(_merge_copy(item, prev, None, False))
            else:
                incoming = src_raw[index] if index < len(src_raw) else None
                merged.append(_merge_copy(item, prev, incoming, index < len(src_raw)))
        return merged
    if isinstance(default, dict):
        src_stored = stored if isinstance(stored, dict) else {}
        src_raw = raw if isinstance(raw, dict) else {}
        merged = {}
        for key, item in default.items():
            present = raw_present and isinstance(raw, dict) and key in src_raw
            merged[key] = _merge_copy(item, src_stored.get(key), src_raw.get(key) if present else None, present)
        return merged
    return stored if stored is not None else default


def merge_site_copy(stored: dict[str, Any], raw: Any) -> dict[str, Any]:
    merged = _merge_copy(DEFAULT_SITE_COPY, stored, raw, isinstance(raw, dict))
    return merged if isinstance(merged, dict) else {}


_OLD_PLANK_FORM = "Nếu TAPTOT nhận diện bạn vỡ form liên tục 5 giây thì thử thách thất bại ngay."


def public_site_copy(stored: dict[str, Any]) -> dict[str, Any]:
    filled = _fill_copy(DEFAULT_SITE_COPY, stored)
    if not isinstance(filled, dict):
        return dict(DEFAULT_SITE_COPY)
    events = filled.get("events")
    plank = events.get("plank") if isinstance(events, dict) else None
    current = DEFAULT_SITE_COPY.get("events", {}).get("plank", {}).get("form")
    if isinstance(plank, dict) and plank.get("form") == _OLD_PLANK_FORM and isinstance(current, str):
        plank["form"] = current
    return filled


def _fill_copy(default: Any, stored: Any) -> Any:
    if isinstance(default, bool):
        return stored if isinstance(stored, bool) else default
    if isinstance(default, str):
        text = stored.strip() if isinstance(stored, str) else ""
        return text or default
    if isinstance(default, list):
        src = stored if isinstance(stored, list) else []
        return [_fill_copy(item, src[index] if index < len(src) else None) for index, item in enumerate(default)]
    if isinstance(default, dict):
        src = stored if isinstance(stored, dict) else {}
        return {key: _fill_copy(value, src.get(key)) for key, value in default.items()}
    return default


def stories_are_visible(raw: str | None) -> bool:
    if raw is None or not str(raw).strip():
        return True
    return str(raw).strip().lower() not in {"0", "false", "no", "off"}


class SitePageMediaService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_public(self) -> dict[str, Any]:
        row = self.db.get(SitePageMedia, 1)
        return self.to_dict(row)

    def upsert(self, payload: dict[str, Any]) -> dict[str, Any]:
        trade_url: str | None = None
        if "bo_cong_thuong_url" in payload:
            trade_url = normalize_trade_notice_url(
                None if payload.get("bo_cong_thuong_url") is None else str(payload.get("bo_cong_thuong_url"))
            )
        footer_links: dict[str, str] = {}
        for key in DEFAULT_FOOTER_LINKS:
            if key in payload and payload[key] is not None:
                footer_links[key] = normalize_footer_href(str(payload[key]))
        row = self.db.get(SitePageMedia, 1)
        if row is None:
            row = SitePageMedia(id=1)
            self.db.add(row)
            self.db.flush()
        if "home_challenge_youtube" in payload or "home_challenge_youtube_id" in payload:
            raw = payload.get("home_challenge_youtube_id") or payload.get("home_challenge_youtube")
            row.home_challenge_youtube_id = parse_youtube_id(raw)
        if "shop_guide_youtube" in payload or "shop_guide_youtube_id" in payload:
            raw = payload.get("shop_guide_youtube_id") or payload.get("shop_guide_youtube")
            row.shop_guide_youtube_id = parse_youtube_id(raw)
        for key in DEFAULT_IMAGES:
            if key in payload and payload[key] is not None:
                url = str(payload[key]).strip()
                setattr(row, key, url or None)
        if "success_stories" in payload and payload["success_stories"] is not None:
            stories = normalize_success_stories(payload["success_stories"], fill_when_missing=True)
            row.success_stories = json.dumps(stories, ensure_ascii=False)
        if "success_stories_visible" in payload and payload["success_stories_visible"] is not None:
            row.success_stories_visible = "1" if payload["success_stories_visible"] else "0"
        if trade_url is not None:
            row.bo_cong_thuong_url = trade_url or None
        for key, href in footer_links.items():
            setattr(row, key, href or None)
        if "page_headers" in payload and payload["page_headers"] is not None:
            merged = merge_page_headers(_parse_page_headers(row.page_headers), payload["page_headers"])
            about = merged.get("about") or {}
            if isinstance(payload["page_headers"], dict):
                about_patch = payload["page_headers"].get("about")
                if isinstance(about_patch, dict) and "image_url" in about_patch:
                    row.about_hero_image_url = about.get("image_url") or None
            row.page_headers = json.dumps(merged, ensure_ascii=False)
        if "site_copy" in payload and payload["site_copy"] is not None:
            merged_copy = merge_site_copy(_parse_site_copy(row.site_copy), payload["site_copy"])
            row.site_copy = json.dumps(merged_copy, ensure_ascii=False)
        row.updated_at = _now()
        self.db.commit()
        self.db.refresh(row)
        return self.to_dict(row)

    def to_dict(self, row: SitePageMedia | None) -> dict[str, Any]:
        data: dict[str, Any] = {
            "home_challenge_youtube_id": (row.home_challenge_youtube_id if row else None)
            or DEFAULT_YOUTUBE_ID,
            "shop_guide_youtube_id": (row.shop_guide_youtube_id if row else None) or DEFAULT_YOUTUBE_ID,
        }
        for key, fallback in DEFAULT_IMAGES.items():
            raw = getattr(row, key, None) if row else None
            data[key] = (raw or None) or fallback
        data["success_stories"] = _stored_stories(row)
        data["success_stories_visible"] = stories_are_visible(
            row.success_stories_visible if row else None
        )
        data["bo_cong_thuong_url"] = ((row.bo_cong_thuong_url if row else None) or "").strip()
        for key, fallback in DEFAULT_FOOTER_LINKS.items():
            raw = getattr(row, key, None) if row else None
            data[key] = ((raw or "").strip()) or fallback
        stored_headers = _parse_page_headers(row.page_headers if row else None)
        data["page_headers"] = public_page_headers(stored_headers, data["about_hero_image_url"])
        data["site_copy"] = public_site_copy(_parse_site_copy(row.site_copy if row else None))
        return data
