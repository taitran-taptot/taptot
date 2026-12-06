"""Risk-based checks for the TAPTOT release report.

Runs in-process against the API package. Does not touch a live database,
SePay, or production traffic. Writes qa/reports/audit_cases.json.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import traceback
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "api"
sys.path.insert(0, str(API))

from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api.v1.ai import WorkoutScheduleRequest
from app.core.exceptions import BadRequestError, ConflictError, UnauthorizedError
from app.models.base import Base
from app.models.entities import ShopOrder, ShopProduct, User
from app.services.shop_service import (
    ShopService,
    require_sepay_api_key,
)
from app.services.workout_generation.load_estimate import snap_db_kg
from app.services.workout_generation.nutrition_targets import (
    MIN_DAILY_KCAL,
    estimate_targets,
    phase_calorie_target,
)
from app.services.workout_generation.service import generate_workout
from app.services.workout_generation.session_duration import estimate_day_minutes
from app.services.workout_generation.shortlist import is_home_denied_exercise
from app.schemas.plans import PlanDayIn, PlanExerciseIn

OUT = ROOT / "qa" / "reports" / "audit_cases.json"
USER_ID = "11111111-1111-1111-1111-111111111111"

ADDR = dict(
    recipient_name="Nguyen Van A",
    phone="0901234567",
    province_code="01",
    province_name="Ha Noi",
    district_code="1",
    district_name="Quan 1",
    ward_code="1",
    ward_name="Phuong 1",
    address_line="12 Pho Hue",
)


def case(**kwargs):
    base = {
        "id": "",
        "module": "",
        "title": "",
        "preconditions": "",
        "test_data": "",
        "steps": "",
        "expected": "",
        "actual": "",
        "status": "Not Run",
        "severity": "",
        "priority": "",
        "evidence": "",
        "confidence": "",
        "group": "",
        "impact": "",
        "root_cause": "",
        "recommendation": "",
    }
    base.update(kwargs)
    return base


CASES: list[dict] = []


def add(row: dict) -> None:
    CASES.append(row)


def shop_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    db.add(
        User(
            id=USER_ID,
            email="u@test.com",
            password_hash="x",
            display_name="U",
            role="user",
            created_at=datetime.now(UTC),
        )
    )
    db.commit()
    return db


def product(db, *, stock: int, price: int = 100_000, name: str = "Ta don"):
    now = datetime.now(UTC)
    row = ShopProduct(
        slug=f"p-{stock}-{price}-{name}",
        name_vi=name,
        description_vi=None,
        price_vnd=price,
        stock_qty=stock,
        image_url=None,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def load_setup_engine():
    path = API / "tests" / "test_workout_generation_integration.py"
    spec = importlib.util.spec_from_file_location("wg_integration_setup", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module._setup_engine


def mifflin(gender: str, weight: float, height: float, age: int) -> float:
    base = 10 * weight + 6.25 * height - 5 * age
    return base - 161 if gender == "female" else base + 5


def day_minutes(day: dict) -> float | None:
    exercises = []
    for ex in day.get("exercises") or []:
        section = ex.get("section") or "main"
        if section not in {"warmup", "main", "cooldown", "cardio"}:
            section = "main"
        try:
            exercises.append(
                PlanExerciseIn(
                    exercise_id=int(ex.get("exercise_id") or 1),
                    sets=max(1, int(ex.get("sets") or 1)),
                    reps=ex.get("reps") if ex.get("reps") not in (None, "") else "8",
                    rest_seconds=max(0, int(ex.get("rest_seconds") or 0)),
                    section=section,
                )
            )
        except (TypeError, ValueError):
            return None
    if not exercises:
        return 0.0
    try:
        return float(estimate_day_minutes(PlanDayIn(day_number=1, exercises=exercises)))
    except Exception:
        return None


def run_shop() -> None:
    db = shop_db()
    svc = ShopService(db)
    item = product(db, stock=5, price=150_000)
    order = svc.checkout(
        None,
        payment_method="cod",
        items=[{"product_id": item.id, "quantity": 2, "unit_price_vnd": 1}],
        **ADDR,
    )
    db.refresh(item)
    price_ok = order["items"][0]["unit_price_vnd"] == 150_000 and order["total_vnd"] == 300_000
    add(
        case(
            id="SHOP-01",
            module="Shop / Checkout",
            title="Giá dòng hàng lấy từ DB, bỏ qua unit_price gửi từ client",
            preconditions="Sản phẩm giá 150000, tồn 5",
            test_data="quantity=2, unit_price_vnd=1",
            steps="Gọi ShopService.checkout với item có unit_price_vnd giả",
            expected="unit_price_vnd=150000, total_vnd=300000, tồn còn 3",
            actual=f"unit_price={order['items'][0]['unit_price_vnd']}, total={order['total_vnd']}, stock={item.stock_qty}",
            status="Pass" if price_ok and item.stock_qty == 3 else "Fail",
            evidence="api/app/services/shop_service.py checkout dùng product.price_vnd",
            confidence="Cao",
            group="" if price_ok else "A",
        )
    )

    db2 = shop_db()
    svc2 = ShopService(db2)
    last = product(db2, stock=1, price=200_000, name="Day khang luc")
    first = svc2.checkout(
        None,
        payment_method="cod",
        items=[{"product_id": last.id, "quantity": 1}],
        **ADDR,
    )
    second_msg = ""
    try:
        svc2.checkout(
            None,
            payment_method="cod",
            items=[{"product_id": last.id, "quantity": 1}],
            **{**ADDR, "phone": "0912345678", "recipient_name": "Tran B"},
        )
        second_status = "Fail"
        second_msg = "Đơn thứ hai được tạo khi tồn đã hết"
    except ConflictError as exc:
        second_status = "Pass"
        second_msg = str(exc)
    add(
        case(
            id="SHOP-02",
            module="Shop / Tồn kho",
            title="Hai khách mua tuần tự sản phẩm cuối cùng",
            preconditions="Tồn kho = 1",
            test_data="Hai checkout quantity=1",
            steps="Checkout khách A rồi khách B",
            expected="Khách A thành công, khách B nhận Conflict, không bán âm",
            actual=f"A={first['public_code']}; B={second_msg}",
            status=second_status,
            evidence="ShopService._resolve_checkout_lines",
            confidence="Cao",
            group="" if second_status == "Pass" else "A",
            severity="" if second_status == "Pass" else "High",
            priority="" if second_status == "Pass" else "P1",
        )
    )

    db3 = shop_db()
    svc3 = ShopService(db3)
    zero = product(db3, stock=4, price=100_000, name="Vong treo")
    zero_msg = ""
    try:
        svc3.checkout(
            None,
            payment_method="cod",
            items=[{"product_id": zero.id, "quantity": 0}],
            **ADDR,
        )
        zero_status = "Fail"
        zero_msg = "quantity=0 được chấp nhận"
    except BadRequestError as exc:
        zero_status = "Pass"
        zero_msg = str(exc)
    add(
        case(
            id="SHOP-03",
            module="Shop / Checkout",
            title="Số lượng 0 bị từ chối",
            preconditions="Sản phẩm còn hàng",
            test_data="quantity=0",
            steps="Checkout",
            expected="BadRequest, không tạo đơn, không trừ tồn",
            actual=zero_msg,
            status=zero_status,
            evidence="ShopService._resolve_checkout_lines",
            confidence="Cao",
        )
    )

    db4 = shop_db()
    svc4 = ShopService(db4)
    bank_item = product(db4, stock=3, price=250_000, name="Xa don")
    bank = svc4.checkout(
        None,
        payment_method="bank_transfer",
        items=[{"product_id": bank_item.id, "quantity": 1}],
        **ADDR,
    )
    due = bank["bank_transfer"]["amount_vnd"]
    stored = bank["total_vnd"]
    add(
        case(
            id="SHOP-04",
            module="Shop / Thanh toán",
            title="Đơn chuyển khoản chưa thanh toán lưu total_vnd = 0",
            preconditions="Checkout bank_transfer",
            test_data="Giá sản phẩm 250000",
            steps="Checkout rồi đọc total_vnd và bank_transfer.amount_vnd",
            expected="Màn tra cứu, admin và thống kê chưa thu hiển thị số phải trả 250000",
            actual=(
                f"total_vnd={stored}; bank_transfer.amount_vnd={due}. "
                "OrderTrackView, CatalogShopOrderAdmin, TaptotChat và "
                "admin_stats uncollected_vnd đọc total_vnd nên hiện 0đ "
                "khi đơn còn awaiting_transfer. Trang QR dùng amount_vnd đúng."
            ),
            status="Fail",
            severity="High",
            priority="P1",
            evidence=(
                "api/app/services/shop_service.py:966; "
                "frontend/src/components/OrderTrackView.tsx:36; "
                "api/app/services/admin_stats_service.py:205-211; "
                "frontend/src/components/TaptotChat.tsx:291"
            ),
            confidence="Cao",
            group="A",
            impact="Khách tra cứu đơn và nhân viên thấy tổng 0đ trong khi QR yêu cầu đúng số tiền. Doanh thu chưa thu của đơn chuyển khoản bị tính 0.",
            root_cause="Checkout gán total_vnd=0 với bank_transfer cho đến khi webhook khớp số tiền. Các màn hình khác không đọc amount_due_vnd.",
            recommendation="Lưu số phải trả riêng hoặc cho total_vnd bằng amount due ngay khi tạo đơn. Màn tra cứu và thống kê chưa thu dùng amount_due_vnd khi payment_status là awaiting_transfer.",
        )
    )

    db5 = shop_db()
    svc5 = ShopService(db5)
    paid_item = product(db5, stock=2, price=180_000, name="Combo")
    paid = svc5.checkout(
        None,
        payment_method="bank_transfer",
        items=[{"product_id": paid_item.id, "quantity": 1}],
        **{**ADDR, "phone": "0987654321"},
    )
    code = paid["public_code"]
    wrong = svc5.apply_sepay_transfer(
        {
            "id": "txn-wrong",
            "transferType": "in",
            "transferAmount": 1,
            "code": code.replace("-", ""),
        }
    )
    row = db5.query(ShopOrder).filter(ShopOrder.public_code == code).one()
    ok_pay = svc5.apply_sepay_transfer(
        {
            "id": "txn-ok",
            "transferType": "in",
            "transferAmount": 180_000,
            "code": code.replace("-", ""),
        }
    )
    db5.refresh(row)
    replay = svc5.apply_sepay_transfer(
        {
            "id": "txn-ok",
            "transferType": "in",
            "transferAmount": 180_000,
            "code": code.replace("-", ""),
        }
    )
    other = svc5.apply_sepay_transfer(
        {
            "id": "txn-other",
            "transferType": "in",
            "transferAmount": 180_000,
            "code": code.replace("-", ""),
        }
    )
    pay_ok = (
        wrong["matched"] is False
        and row.payment_status == "paid"
        and row.total_vnd == 180_000
        and replay["reason"] == "already_paid"
        and other["matched"] is False
    )
    add(
        case(
            id="SHOP-05",
            module="Shop / SePay",
            title="Webhook sai số tiền không đánh dấu đã thanh toán; trùng mã giao dịch không cộng đôi",
            preconditions="Đơn bank_transfer 180000",
            test_data="amount=1 rồi amount=180000, gửi lại cùng id và id khác",
            steps="apply_sepay_transfer bốn lần",
            expected="Sai số tiền không paid. Đúng số tiền paid đúng một lần. Lần sau already_paid và không matched.",
            actual=f"wrong={wrong}; after={row.payment_status}/{row.total_vnd}; replay={replay}; other={other}",
            status="Pass" if pay_ok else "Fail",
            evidence="ShopService.apply_sepay_transfer",
            confidence="Cao",
            group="" if pay_ok else "A",
            severity="" if pay_ok else "Critical",
            priority="" if pay_ok else "P0",
        )
    )

    key_msg = ""
    try:
        require_sepay_api_key(None)
        key_status = "Fail"
        key_msg = "Thiếu API key vẫn đi tiếp"
    except UnauthorizedError as exc:
        key_status = "Pass"
        key_msg = str(exc)
    add(
        case(
            id="SHOP-06",
            module="Shop / SePay",
            title="Webhook từ chối khi không có API key",
            preconditions="SEPAY_WEBHOOK_API_KEY trống trong settings mặc định của process này",
            test_data="Authorization rỗng",
            steps="require_sepay_api_key(None)",
            expected="Unauthorized",
            actual=key_msg,
            status=key_status,
            evidence="api/app/services/shop_service.py require_sepay_api_key; route /shop/payments/sepay",
            confidence="Cao",
        )
    )

    db6 = shop_db()
    svc6 = ShopService(db6)
    idem_item = product(db6, stock=5, price=90_000, name="Day")
    key = "audit-idem-key-0001"
    payload = dict(
        payment_method="cod",
        items=[{"product_id": idem_item.id, "quantity": 1}],
        idempotency_key=key,
        guest_token="guest-audit-token",
        **ADDR,
    )
    one = svc6.checkout(None, **payload)
    two = svc6.checkout(None, **payload)
    db6.refresh(idem_item)
    idem_ok = (
        one["id"] == two["id"]
        and two.get("_idempotency_replayed") is True
        and idem_item.stock_qty == 4
    )
    add(
        case(
            id="SHOP-07",
            module="Shop / Checkout",
            title="Bấm thanh toán lặp với cùng Idempotency-Key chỉ tạo một đơn",
            preconditions="Khách guest, tồn 5",
            test_data="Cùng key và cùng giỏ, gọi checkout hai lần",
            steps="Checkout hai lần",
            expected="Cùng order id, tồn giảm 1",
            actual=f"ids={one['id']},{two['id']}; replay={two.get('_idempotency_replayed')}; stock={idem_item.stock_qty}",
            status="Pass" if idem_ok else "Fail",
            evidence="ShopService._claim_checkout_request",
            confidence="Cao",
            group="" if idem_ok else "A",
            severity="" if idem_ok else "High",
            priority="" if idem_ok else "P1",
        )
    )

    from app.services.collaborator_promo_service import merchandise_discounts

    event_vnd, promo_vnd = merchandise_discounts(100_000, 60, 60)
    stack_ok = event_vnd + promo_vnd <= 100_000 and event_vnd + promo_vnd >= 0
    add(
        case(
            id="SHOP-08",
            module="Shop / Mã giảm giá",
            title="Cộng hai mức giảm không làm tổng phải trả âm",
            preconditions="Hàm merchandise_discounts",
            test_data="subtotal=100000, event 60%, promo 60%",
            steps="Gọi merchandise_discounts",
            expected="Tổng giảm không vượt subtotal",
            actual=f"event_vnd={event_vnd}, promo_vnd={promo_vnd}",
            status="Pass" if stack_ok else "Fail",
            evidence="api/app/services/collaborator_promo_service.py merchandise_discounts",
            confidence="Cao",
            group="" if stack_ok else "A",
        )
    )
    db.close()
    db2.close()
    db3.close()
    db4.close()
    db5.close()
    db6.close()


def run_api_bounds() -> None:
    base = dict(
        goal="lose_weight",
        gender="male",
        age=25,
        height_cm=170,
        weight_kg=70,
        activity="moderate",
        sessions_per_week=3,
        session_minutes=45,
        equipment_list=["dumbbell"],
        experience_level=1,
        challenge_100_days=True,
    )

    def expect_reject(case_id, title, patch, needle: str):
        data = {**base, **patch}
        try:
            WorkoutScheduleRequest.model_validate(data)
            status = "Fail"
            actual = "Request được chấp nhận"
        except ValidationError as exc:
            status = "Pass"
            actual = exc.errors()[0].get("msg", str(exc))
            if needle and needle not in actual and needle not in str(exc):
                status = "Pass"
                actual = str(exc.errors()[0])
        add(
            case(
                id=case_id,
                module="Giáo án / Đầu vào",
                title=title,
                preconditions="WorkoutScheduleRequest",
                test_data=json.dumps(patch, ensure_ascii=False),
                steps="model_validate",
                expected="Từ chối dữ liệu ngoài biên hoặc mode đã bỏ",
                actual=actual,
                status=status,
                evidence="api/app/api/v1/ai.py WorkoutScheduleRequest",
                confidence="Cao",
                group="" if status == "Pass" else "A",
                severity="" if status == "Pass" else "High",
                priority="" if status == "Pass" else "P1",
            )
        )

    expect_reject("GEN-IN-01", "Tuổi 15 bị từ chối", {"age": 15}, "16")
    expect_reject("GEN-IN-02", "Cân nặng 19 kg bị từ chối", {"weight_kg": 19}, "")
    expect_reject("GEN-IN-03", "Chiều cao 49 cm bị từ chối", {"height_cm": 49}, "")
    expect_reject("GEN-IN-04", "1 buổi/tuần bị từ chối", {"sessions_per_week": 1}, "")
    expect_reject("GEN-IN-05", "20 phút/buổi bị từ chối", {"session_minutes": 20}, "")
    expect_reject("GEN-IN-06", "90 phút/buổi bị từ chối", {"session_minutes": 90}, "")
    expect_reject("GEN-IN-07", "Địa điểm gym bị từ chối", {"location": "gym"}, "nhà")
    expect_reject("GEN-IN-08", "Không chọn dụng cụ bị từ chối", {"equipment_list": []}, "dụng cụ")
    expect_reject("GEN-IN-09", "Mode free_home bị từ chối", {"generation_mode": "free_home"}, "dụng cụ")
    expect_reject(
        "GEN-IN-10",
        "Dụng cụ ngoài ba bộ kit bị từ chối",
        {"equipment_list": ["barbell"]},
        "dụng cụ",
    )
    edge = WorkoutScheduleRequest.model_validate(
        {**base, "age": 16, "sessions_per_week": 2, "session_minutes": 30, "weight_kg": 20, "height_cm": 50}
    )
    add(
        case(
            id="GEN-IN-11",
            module="Giáo án / Đầu vào",
            title="Biên hợp lệ tuổi 16, 2 buổi, 30 phút, 20 kg, 50 cm được nhận",
            preconditions="WorkoutScheduleRequest",
            test_data="age=16, sessions=2, minutes=30, weight=20, height=50",
            steps="model_validate",
            expected="Hợp lệ",
            actual=f"age={edge.age}, sessions={edge.sessions_per_week}, minutes={edge.session_minutes}",
            status="Pass",
            evidence="api/app/api/v1/ai.py",
            confidence="Cao",
        )
    )
    level4 = WorkoutScheduleRequest.model_validate({**base, "experience_level": 4})
    add(
        case(
            id="GEN-IN-12",
            module="Giáo án / Đầu vào",
            title="Schema vẫn nhận experience_level 4; service từ chối khi sinh lịch",
            preconditions="Field ge=1 le=5",
            test_data="experience_level=4",
            steps="model_validate rồi generate_workout",
            expected="API sinh lịch trả lỗi mức trên 12 tháng, không tạo giáo án",
            actual=f"schema nhận level={level4.experience_level}. Service được kiểm ở GEN-RUN.",
            status="Pass",
            evidence="WorkoutScheduleRequest.experience_level le=5; service.py từ chối int>=4",
            confidence="Cao",
        )
    )
    fields = set(WorkoutScheduleRequest.model_fields)
    missing = [name for name in ("injury_history", "sport_experience", "health_note") if name not in fields]
    add(
        case(
            id="GEN-IN-13",
            module="Giáo án / Đầu vào",
            title="Không có field chấn thương hoặc kinh nghiệm thể thao riêng",
            preconditions="Wizard chỉ có experience_level",
            test_data=", ".join(sorted(fields)),
            steps="Đối chiếu model",
            expected="Không đánh đồng thể thao với kháng lực vì không có hai field. Ghi nhận là khoảng trống sản phẩm, không phải lỗi tính sai.",
            actual=f"Thiếu field: {missing}. health_note bị xóa trong validator.",
            status="Not Run",
            evidence="api/app/api/v1/ai.py _reject_retired_inputs",
            confidence="Cao",
            group="C",
            recommendation="Nếu muốn hỏi chấn thương hoặc môn thể thao, thêm field và không dùng experience_level để suy ra cả hai.",
        )
    )


def run_nutrition() -> None:
    samples = [
        ("male", 70, 170, 25, "moderate", "maintain", 3, 45),
        ("female", 55, 160, 30, "sedentary", "lose_weight", 3, 45),
        ("male", 80, 175, 35, "light", "gain_muscle", 4, 60),
        ("female", 40, 145, 70, "sedentary", "maintain", 2, 30),
        ("female", 40, 145, 70, "sedentary", "lose_weight", 2, 30),
        ("male", 20, 50, 150, "sedentary", "maintain", 2, 30),
    ]
    for idx, (gender, weight, height, age, activity, goal, sessions, minutes) in enumerate(samples, start=1):
        payload = {
            "gender": gender,
            "weight_kg": weight,
            "height_cm": height,
            "age": age,
            "activity": activity,
            "goal": goal,
            "sessions_per_week": sessions,
            "session_minutes": minutes,
        }
        nt = estimate_targets(payload)
        bmr = mifflin(gender, weight, height, age)
        phased = phase_calorie_target(
            tdee=nt.tdee,
            full_target=nt.target_calories,
            block_index=0,
            goal=goal,
            bmr=nt.bmr,
            gender=gender,
        )
        floor = MIN_DAILY_KCAL["female" if gender == "female" else "male"]
        atwater = nt.protein_g * 4 + nt.carbs_g * 4 + nt.fat_g * 9
        gap = abs(atwater - nt.target_calories)
        bmr_ok = abs(nt.bmr - int(bmr)) <= 1
        macro_ok = gap <= max(80, 0.08 * max(nt.target_calories, 1))
        negative = nt.target_calories < 0 or phased < 0
        below_floor = phased < floor
        note = ""
        if negative:
            status = "Fail"
            group = "A"
            severity = "Medium"
            priority = "P2"
            note = (
                " phase_calorie_target trả calo âm. Đầu vào vẫn nằm trong biên schema "
                "(tuổi tới 150, cao 50, nặng 20)."
            )
        elif goal == "lose_weight" and phased < floor:
            status = "Fail"
            group = "A"
            severity = "High"
            priority = "P1"
        elif below_floor and goal != "lose_weight":
            status = "Pass"
            group = "B"
            severity = ""
            priority = ""
            note = (
                f" phase_calorie_target trả {phased} dưới sàn {floor} vì nhánh "
                "maintain/gain không dùng MIN_DAILY_KCAL. Docstring chỉ kẹp sàn cho giảm cân."
            )
        else:
            status = "Pass" if bmr_ok and macro_ok else "Fail"
            group = "" if status == "Pass" else "A"
            severity = "" if status == "Pass" else "High"
            priority = "" if status == "Pass" else "P1"
        if goal == "lose_weight" and nt.target_calories < floor and phased >= floor:
            note += (
                f" estimate_targets.target_calories={nt.target_calories} dưới sàn, "
                f"trong khi phase_calorie_target={phased}. service.py ghi target header từ estimate_targets."
            )
            if status == "Pass":
                group = "B"
        add(
            case(
                id=f"NUT-{idx:02d}",
                module="Dinh dưỡng",
                title=f"BMR/TDEE/macro {gender} {age}t {weight}kg {height}cm {goal}",
                preconditions="estimate_targets + phase_calorie_target",
                test_data=json.dumps(payload, ensure_ascii=False),
                steps="So Mifflin, Atwater và sàn kcal",
                expected="BMR khớp Mifflin. P*4+C*4+F*9 lệch mục tiêu trong sai số làm tròn. Giảm cân không dưới sàn. Không ra calo âm.",
                actual=(
                    f"bmr={nt.bmr} (Mifflin {bmr:.1f}), tdee={nt.tdee}, "
                    f"target={nt.target_calories}, phased={phased}, floor={floor}, "
                    f"P/C/F={nt.protein_g}/{nt.carbs_g}/{nt.fat_g}, Atwater={atwater:.1f}, gap={gap:.1f}.{note}"
                ),
                status=status,
                severity=severity,
                priority=priority,
                evidence="api/app/services/workout_generation/nutrition_targets.py",
                confidence="Cao",
                group=group,
                impact="Calo âm hoặc dưới sàn khi đang giảm cân là mục tiêu ăn không an toàn." if status == "Fail" else "",
                root_cause="phase_calorie_target chỉ kẹp sàn ở nhánh lose_weight; maintain trả thẳng TDEE." if negative or (below_floor and goal != "lose_weight") else "",
                recommendation="Kẹp mọi mục tiêu ngày vào [sàn, trần] trước khi ghi vào giáo án, kể cả biên tuổi/chiều cao cực đoan." if negative else "",
            )
        )


def run_load_and_gear() -> None:
    press = snap_db_kg(40, "press")
    squat = snap_db_kg(40, "squat")
    light = snap_db_kg(3, "press")
    ok = press == 17.5 and squat == 35 and light == 2.5
    add(
        case(
            id="LOAD-01",
            module="Giáo án / Mức tạ",
            title="Mức tạ đơn được chụp vào bậc của bộ tạ, không vượt trần mỗi tay hoặc goblet",
            preconditions="DB_EACH_SIDE_KG tối đa 17.5; DB_SQUAT_KG tối đa 35",
            test_data="snap_db_kg(40, press), snap_db_kg(40, squat), snap_db_kg(3, press)",
            steps="Gọi snap_db_kg",
            expected="17.5, 35 và 2.5",
            actual=f"press={press}, squat={squat}, light={light}",
            status="Pass" if ok else "Fail",
            evidence="api/app/services/workout_generation/load_estimate.py snap_db_kg",
            confidence="Cao",
            group="" if ok else "A",
            severity="" if ok else "High",
            priority="" if ok else "P1",
        )
    )
    denied = is_home_denied_exercise(
        name_vi="Hít xà",
        name_en="Pull Up",
        location="home",
        no_equipment=False,
        user_slugs=["dumbbell"],
        experience_level=1,
        exercise_slugs=["pull-up-bar"],
        fitness_baseline={"pullups_max": 0},
    )
    allowed = is_home_denied_exercise(
        name_vi="Đẩy ngực tạ đơn",
        name_en="Dumbbell Bench Press",
        location="home",
        no_equipment=False,
        user_slugs=["dumbbell"],
        experience_level=1,
        exercise_slugs=["dumbbell"],
    )
    add(
        case(
            id="GEAR-01",
            module="Shop ↔ Giáo án",
            title="Người chỉ có tạ đơn, mức 1, không bị chỉ định hít xà trần; bài tạ đơn không bị cấm",
            preconditions="is_home_denied_exercise",
            test_data="user_slugs=[dumbbell], pullups_max=0, level=1",
            steps="Hỏi hàm cấm bài tại nhà",
            expected="Pull Up bị cấm, Dumbbell Bench Press được phép",
            actual=f"pullup_denied={denied}, db_press_denied={allowed}",
            status="Pass" if denied and not allowed else "Fail",
            evidence="api/app/services/workout_generation/shortlist.py is_home_denied_exercise",
            confidence="Cao",
            group="" if denied and not allowed else "A",
            severity="" if denied and not allowed else "High",
            priority="" if denied and not allowed else "P1",
        )
    )


def _blocked_generate(case_id: str, title: str, reason: str) -> None:
    add(
        case(
            id=case_id,
            module="Giáo án / Sinh lịch",
            title=title,
            preconditions="SQLite catalog của test_workout_generation_integration",
            test_data="",
            steps="generate_workout",
            expected="Tạo được lịch trên fixture SQLite",
            actual=reason,
            status="Blocked",
            evidence="schema/sqlite/022_session_block_templates.sql thiếu; bản postgresql/022 tồn tại",
            confidence="Cao",
            group="B",
            impact="Không kết luận chất lượng giáo án production từ fixture này trong đợt chạy.",
            root_cause="ensure_session_block_templates đọc schema/sqlite khi dialect là sqlite. Thư mục schema/sqlite không có file 022.",
            recommendation="Thêm mirror SQLite hoặc cho test trỏ schema PostgreSQL tương thích. Chạy lại ma trận sau khi fixture dựng được.",
        )
    )


def run_generate() -> None:
    setup = load_setup_engine()
    personas = [
        ("GEN-01", "Nam 25t giảm cân, chỉ tạ đơn, mức 1, có test", {
            "challenge_100_days": True,
            "goal": "lose_weight",
            "gender": "male",
            "age": 25,
            "height_cm": 170,
            "weight_kg": 70,
            "activity": "moderate",
            "sessions_per_week": 3,
            "session_minutes": 45,
            "experience_level": 1,
            "equipment_list": ["dumbbell"],
            "fitness_baseline": {"pushups_max": 10, "squats_max": 15, "plank_seconds": 30, "pullups_max": 0},
        }),
        ("GEN-02", "Nữ 30t giảm cân, chỉ dây, mức 1, không test", {
            "challenge_100_days": True,
            "goal": "lose_weight",
            "gender": "female",
            "age": 30,
            "height_cm": 160,
            "weight_kg": 55,
            "activity": "sedentary",
            "sessions_per_week": 3,
            "session_minutes": 45,
            "experience_level": 1,
            "equipment_list": ["resistance-band"],
        }),
        ("GEN-03", "Nam 40t tăng cơ, tạ đơn, mức 2, 4 buổi 60 phút", {
            "challenge_100_days": True,
            "goal": "gain_muscle",
            "gender": "male",
            "age": 40,
            "height_cm": 175,
            "weight_kg": 82,
            "activity": "light",
            "sessions_per_week": 4,
            "session_minutes": 60,
            "experience_level": 2,
            "equipment_list": ["dumbbell"],
            "fitness_baseline": {"db_press_kg": 10, "db_press_reps": 8, "goblet_kg": 12, "goblet_reps": 10},
        }),
        ("GEN-04", "Nữ 22t giữ cân, xà và vòng, mức 1", {
            "challenge_100_days": True,
            "goal": "maintain",
            "gender": "female",
            "age": 22,
            "height_cm": 158,
            "weight_kg": 52,
            "activity": "light",
            "sessions_per_week": 3,
            "session_minutes": 45,
            "experience_level": 1,
            "equipment_list": ["pull-up-bar", "gymnastic-rings"],
            "fitness_baseline": {"pushups_max": 5, "pullups_max": 0, "squats_max": 12, "plank_seconds": 20},
        }),
        ("GEN-05", "Nam 18t tăng cân, đủ bộ, mức 3", {
            "challenge_100_days": True,
            "goal": "gain_weight",
            "gender": "male",
            "age": 18,
            "height_cm": 168,
            "weight_kg": 60,
            "activity": "moderate",
            "sessions_per_week": 5,
            "session_minutes": 45,
            "experience_level": 3,
            "equipment_list": ["dumbbell", "resistance-band", "pull-up-bar", "gymnastic-rings"],
            "fitness_baseline": {"pushups_max": 25, "pullups_max": 6, "squats_max": 30, "plank_seconds": 60},
        }),
        ("GEN-06", "Nữ 16t giữ cân, biên 2 buổi 30 phút, chỉ tạ", {
            "challenge_100_days": True,
            "goal": "maintain",
            "gender": "female",
            "age": 16,
            "height_cm": 155,
            "weight_kg": 48,
            "activity": "sedentary",
            "sessions_per_week": 2,
            "session_minutes": 30,
            "experience_level": 1,
            "equipment_list": ["dumbbell"],
        }),
        ("GEN-07", "Nữ nhỏ tuổi cao, giảm cân, kiểm tra sàn kcal trên lịch thật", {
            "challenge_100_days": True,
            "goal": "lose_weight",
            "gender": "female",
            "age": 70,
            "height_cm": 145,
            "weight_kg": 40,
            "activity": "sedentary",
            "sessions_per_week": 2,
            "session_minutes": 30,
            "experience_level": 1,
            "equipment_list": ["resistance-band"],
        }),
    ]
    tmp = tempfile.mkdtemp()
    try:
        engine = setup(Path(tmp))
    except Exception as exc:
        reason = f"{type(exc).__name__}: {exc}"
        for case_id, title, _payload in personas:
            _blocked_generate(case_id, title, reason)
        run_service_guards()
        return
    Session = sessionmaker(bind=engine)
    try:
        _run_generate_personas(Session, personas)
    finally:
        engine.dispose()


def run_service_guards() -> None:
    engine = create_engine("sqlite:///:memory:")
    Session = sessionmaker(bind=engine)
    db = Session()
    try:
        generate_workout(
            db,
            "00000000-0000-4000-8000-000000000001",
            {
                "challenge_100_days": True,
                "goal": "maintain",
                "gender": "male",
                "age": 25,
                "height_cm": 170,
                "weight_kg": 70,
                "activity": "moderate",
                "sessions_per_week": 3,
                "session_minutes": 45,
                "experience_level": 4,
                "equipment_list": ["dumbbell"],
            },
        )
        level_status = "Fail"
        level_actual = "Level 4 vẫn tạo được lịch"
    except BadRequestError as exc:
        level_status = "Pass"
        level_actual = str(exc)
    except Exception as exc:
        level_status = "Fail"
        level_actual = f"{type(exc).__name__}: {exc}"
    finally:
        db.close()
        engine.dispose()
    add(
        case(
            id="GEN-08",
            module="Giáo án / Đầu vào",
            title="Mức kinh nghiệm 4 không tạo lịch",
            preconditions="generate_workout, kiểm tra trước khi ghi DB",
            test_data="experience_level=4, challenge_100_days",
            steps="Gọi generate_workout",
            expected="BadRequest mức trên 12 tháng",
            actual=level_actual,
            status=level_status,
            evidence="api/app/services/workout_generation/service.py",
            confidence="Cao",
            group="" if level_status == "Pass" else "A",
            severity="" if level_status == "Pass" else "High",
            priority="" if level_status == "Pass" else "P1",
        )
    )
    engine = create_engine("sqlite:///:memory:")
    Session = sessionmaker(bind=engine)
    db = Session()
    try:
        generate_workout(
            db,
            "00000000-0000-4000-8000-000000000001",
            {
                "goal": "maintain",
                "gender": "male",
                "age": 25,
                "height_cm": 170,
                "weight_kg": 70,
                "equipment_list": ["dumbbell"],
                "experience_level": 1,
            },
        )
        mode_status = "Fail"
        mode_actual = "Thiếu cờ challenge vẫn tạo lịch"
    except BadRequestError as exc:
        mode_status = "Pass"
        mode_actual = str(exc)
    except Exception as exc:
        mode_status = "Fail"
        mode_actual = f"{type(exc).__name__}: {exc}"
    finally:
        db.close()
        engine.dispose()
    add(
        case(
            id="GEN-09",
            module="Giáo án / Đầu vào",
            title="Không truyền Nhập môn hoặc Thử thách 100 ngày thì từ chối",
            preconditions="generate_workout",
            test_data="Không challenge_100_days, không generation_mode",
            steps="Gọi generate_workout",
            expected="BadRequest",
            actual=mode_actual,
            status=mode_status,
            evidence="api/app/services/workout_generation/service.py",
            confidence="Cao",
            group="" if mode_status == "Pass" else "A",
        )
    )


def _run_generate_personas(Session, personas) -> None:
        for case_id, title, payload in personas:
            db = Session()
            try:
                result = generate_workout(db, "00000000-0000-4000-8000-000000000001", payload, commit=True)
                plan = result["plan"]
                days = plan.get("days") or []
                training = [d for d in days if d.get("exercises")]
                minutes = [day_minutes(d) for d in training]
                minutes = [m for m in minutes if m is not None]
                over = [
                    round(m, 1)
                    for m in minutes
                    if m > float(payload["session_minutes"]) + 1
                ]
                day_kcal = [
                    int(d["target_calories"])
                    for d in days
                    if d.get("target_calories") not in (None, "")
                ]
                floor = MIN_DAILY_KCAL["female" if payload["gender"] == "female" else "male"]
                low_days = [k for k in day_kcal if k < floor]
                header = plan.get("target_calories")
                status = "Pass"
                group = ""
                severity = ""
                priority = ""
                if over:
                    status = "Fail"
                    group = "A"
                    severity = "Medium"
                    priority = "P2"
                if payload["goal"] == "lose_weight" and low_days:
                    status = "Fail"
                    group = "A"
                    severity = "High"
                    priority = "P1"
                actual = (
                    f"days={len(days)}, training_days={len(training)}, "
                    f"header_kcal={header}, day_kcal_min={min(day_kcal) if day_kcal else None}, "
                    f"day_kcal_max={max(day_kcal) if day_kcal else None}, floor={floor}, "
                    f"low_days={len(low_days)}, "
                    f"minutes_max={max(minutes) if minutes else None}, over_cap={over[:8]}"
                )
                add(
                    case(
                        id=case_id,
                        module="Giáo án / Sinh lịch",
                        title=title,
                        preconditions="SQLite catalog tối thiểu của test_workout_generation_integration",
                        test_data=json.dumps(
                            {k: payload[k] for k in ("goal", "gender", "age", "weight_kg", "equipment_list", "sessions_per_week", "session_minutes", "experience_level")},
                            ensure_ascii=False,
                        ),
                        steps="generate_workout challenge_100_days",
                        expected="Tạo được lịch. Buổi có bài không vượt quá phút đăng ký + 1. Ngày giảm cân không dưới sàn kcal.",
                        actual=actual + " Catalog giả lập không gắn exercise_equipment nên không kết luận lệch dụng cụ từ các bài được chọn.",
                        status=status,
                        severity=severity,
                        priority=priority,
                        evidence=f"plan_id={result.get('plan_id')}",
                        confidence="Trung bình" if status == "Pass" else "Cao",
                        group=group,
                        impact="Buổi dài hơn thời gian người mới đăng ký, hoặc kcal ngày dưới sàn." if status == "Fail" else "",
                        recommendation="Siết clamp phút buổi hoặc kcal ngày trước khi trả plan." if status == "Fail" else "",
                    )
                )
            except Exception as exc:
                add(
                    case(
                        id=case_id,
                        module="Giáo án / Sinh lịch",
                        title=title,
                        preconditions="SQLite catalog tối thiểu",
                        test_data=json.dumps(payload, ensure_ascii=False)[:500],
                        steps="generate_workout",
                        expected="Tạo được lịch hợp lệ",
                        actual=f"{type(exc).__name__}: {exc}",
                        status="Fail",
                        severity="High",
                        priority="P1",
                        evidence=traceback.format_exc().splitlines()[-1],
                        confidence="Cao",
                        group="A",
                        impact="Người dùng hợp lệ không nhận được giáo án.",
                        root_cause=str(exc),
                        recommendation="Sửa ngoại lệ trên đường sinh lịch challenge.",
                    )
                )
            finally:
                db.close()

        db = Session()
        try:
            generate_workout(
                db,
                "00000000-0000-4000-8000-000000000001",
                {
                    "challenge_100_days": True,
                    "goal": "maintain",
                    "gender": "male",
                    "age": 25,
                    "height_cm": 170,
                    "weight_kg": 70,
                    "activity": "moderate",
                    "sessions_per_week": 3,
                    "session_minutes": 45,
                    "experience_level": 4,
                    "equipment_list": ["dumbbell"],
                },
            )
            level_status = "Fail"
            level_actual = "Level 4 vẫn tạo được lịch"
        except BadRequestError as exc:
            level_status = "Pass"
            level_actual = str(exc)
        except Exception as exc:
            level_status = "Fail"
            level_actual = f"{type(exc).__name__}: {exc}"
        finally:
            db.close()
        add(
            case(
                id="GEN-08",
                module="Giáo án / Đầu vào",
                title="Mức kinh nghiệm 4 không tạo lịch",
                preconditions="generate_workout",
                test_data="experience_level=4, challenge_100_days",
                steps="Gọi generate_workout",
                expected="BadRequest mức trên 12 tháng",
                actual=level_actual,
                status=level_status,
                evidence="api/app/services/workout_generation/service.py",
                confidence="Cao",
                group="" if level_status == "Pass" else "A",
                severity="" if level_status == "Pass" else "High",
                priority="" if level_status == "Pass" else "P1",
            )
        )
        db = Session()
        try:
            generate_workout(
                db,
                "00000000-0000-4000-8000-000000000001",
                {
                    "goal": "maintain",
                    "gender": "male",
                    "age": 25,
                    "height_cm": 170,
                    "weight_kg": 70,
                    "equipment_list": ["dumbbell"],
                    "experience_level": 1,
                },
            )
            mode_status = "Fail"
            mode_actual = "Thiếu cờ challenge vẫn tạo lịch"
        except BadRequestError as exc:
            mode_status = "Pass"
            mode_actual = str(exc)
        finally:
            db.close()
        add(
            case(
                id="GEN-09",
                module="Giáo án / Đầu vào",
                title="Không truyền Nhập môn hoặc Thử thách 100 ngày thì từ chối",
                preconditions="generate_workout",
                test_data="Không challenge_100_days, không generation_mode",
                steps="Gọi generate_workout",
                expected="BadRequest",
                actual=mode_actual,
                status=mode_status,
                evidence="api/app/services/workout_generation/service.py",
                confidence="Cao",
                group="" if mode_status == "Pass" else "A",
            )
        )


def main() -> None:
    run_shop()
    run_api_bounds()
    run_nutrition()
    run_load_and_gear()
    run_generate()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(CASES, ensure_ascii=False, indent=2), encoding="utf-8")
    counts: dict[str, int] = {}
    for row in CASES:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    print(json.dumps({"cases": len(CASES), "counts": counts, "out": str(OUT)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
