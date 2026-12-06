"""Persist one plan per kit for the full schedule grid and write /lich/{token} lines.

Grid: 3 kits x nam/nữ x level 1–3 x 2–6 buổi x 45/60 phút = 180.
Guest plans on the local database. Reuses the 18 kit plans already created.
"""

from __future__ import annotations

import json
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
API = ROOT / "api"
SCRIPTS = Path(__file__).resolve().parent
for p in (str(API), str(SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

from export_challenge_ui_cases_xlsx import pick_food_ids
from export_kit_load_cases_xlsx import baseline_for
from app.core.database import SessionLocal
from app.models.entities import UserDailyPlan
from app.services.workout_generation.schedule_case_matrix import (
    GENDERS,
    LEVELS,
    MINUTES,
    SESSIONS,
)
from app.services.workout_generation.service import generate_workout

OUT = ROOT / "docs" / "testing" / "quy-chuan-3kit-links.txt"
CKPT = ROOT / "docs" / "testing" / "quy-chuan-3kit-links.ckpt.jsonl"
OLD_CKPT = ROOT / "docs" / "testing" / "quy-chuan-78-links.ckpt.jsonl"

KITS = (
    ("resistance-band", "dây kháng lực", ("resistance-band",)),
    ("dumbbell", "tạ đơn", ("dumbbell",)),
    ("bar-and-rings", "xà và vòng", ("pull-up-bar", "gymnastic-rings")),
)

PROFILES = {
    "male": {"age": 25, "height_cm": 170.0, "weight_kg": 70.0, "activity": "moderate"},
    "female": {"age": 25, "height_cm": 160.0, "weight_kg": 55.0, "activity": "moderate"},
}
LEVEL_VI = {
    1: "Người mới bắt đầu (0–1 tháng)",
    2: "Đã có thói quen vận động (1–6 tháng)",
    3: "Tập hoặc chơi thể thao đều (>6 tháng)",
}
GENDER_VI = {"male": "Nam", "female": "Nữ"}
def iter_kit_cases() -> list[dict]:
    rows: list[dict] = []
    for kit_id, kit_vi, equip in KITS:
        for gender in GENDERS:
            for level in LEVELS:
                for sessions in SESSIONS:
                    for minutes in MINUTES:
                        mark = "F" if gender == "female" else "M"
                        rows.append(
                            {
                                "case_id": f"{mark}_L{level}_{sessions}d_{minutes}m_home_{kit_id}",
                                "gender": gender,
                                "level": level,
                                "sessions": sessions,
                                "minutes": minutes,
                                "kit_id": kit_id,
                                "kit_vi": kit_vi,
                                "equipment": equip,
                            }
                        )
    return rows


def _read_ckpt(path: Path) -> dict[str, dict]:
    done: dict[str, dict] = {}
    if not path.exists():
        return done
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get("share_token"):
            done[str(row["case_id"])] = row
    return done


def load_done() -> dict[str, dict]:
    done = _read_ckpt(CKPT)
    for case_id, row in _read_ckpt(OLD_CKPT).items():
        if "home_all" in case_id or case_id in done:
            continue
        done[case_id] = row
    return done


def append_ckpt(row: dict) -> None:
    CKPT.parent.mkdir(parents=True, exist_ok=True)
    with CKPT.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def label_for(row: dict) -> str:
    buoi = (
        f"{row['sessions_requested']} buổi/tuần"
        if row["sessions_actual"] == row["sessions_requested"]
        else f"xin {row['sessions_requested']} buổi, lịch lưu {row['sessions_actual']} buổi/tuần"
    )
    return (
        f"{row['gender_vi']} · {row['kit_vi']} · {row['level_vi']} · "
        f"{buoi} · {row['minutes']} phút · giảm cân · {row['week_code']}"
    )


def write_links(rows: list[dict]) -> None:
    lines = [
        "180 lịch: dây kháng lực, tạ đơn, xà và vòng. Mỗi kit một lưới đủ nam/nữ, level, buổi và phút.",
        "Mỗi link là một lịch khách trên database local (localhost/taptot).",
        "Mở bằng site đang trỏ vào database này, dạng /lich/<mã>.",
        "Input chung: thử thách 100 ngày, mục tiêu giảm cân, vận động vừa, không focus, bài test mức ok.",
        "Nam 25 tuổi, 170 cm, 70 kg. Nữ 25 tuổi, 160 cm, 55 kg.",
        "",
    ]
    for row in rows:
        lines.append(label_for(row))
        if row.get("share_token"):
            lines.append(f"lich/{row['share_token']}")
        else:
            lines.append(f"LỖI: {row.get('error')}")
        lines.append("")
    OUT.write_text("\n".join(lines), encoding="utf-8")


def payload_for(case: dict, food_ids: list[int]) -> dict:
    profile = PROFILES[case["gender"]]
    baseline = baseline_for(case["kit_id"], case["gender"], case["level"], "ok")
    return {
        "goal": "lose_weight",
        "gender": case["gender"],
        "age": profile["age"],
        "height_cm": profile["height_cm"],
        "weight_kg": profile["weight_kg"],
        "activity": profile["activity"],
        "sessions_per_week": case["sessions"],
        "session_minutes": case["minutes"],
        "location": "home",
        "focus_areas": [],
        "equipment_list": list(case["equipment"]),
        "food_ids": list(food_ids),
        "experience_level": case["level"],
        "ai_suggest_foods": False,
        "fitness_baseline": baseline,
        "duration_weeks": 14,
        "challenge_100_days": True,
    }


def _row_from_case(case: dict, **extra) -> dict:
    stored = extra.get("sessions_actual", case["sessions"] if case["level"] > 1 else min(case["sessions"], 5))
    return {
        "case_id": case["case_id"],
        "gender_vi": GENDER_VI[case["gender"]],
        "kit_vi": case["kit_vi"],
        "level_vi": LEVEL_VI[case["level"]],
        "sessions_requested": case["sessions"],
        "sessions_actual": stored,
        "minutes": case["minutes"],
        "week_code": extra.get("week_code") or "",
        "share_token": extra.get("share_token"),
        "plan_id": extra.get("plan_id"),
        "error": extra.get("error"),
    }


def main() -> None:
    cases = iter_kit_cases()
    done = load_done()
    db = SessionLocal()
    try:
        food_ids = pick_food_ids(db)
    finally:
        db.close()
    print(f"cases={len(cases)} food_ids={food_ids}", flush=True)
    for index, case in enumerate(cases, start=1):
        if case["case_id"] in done and done[case["case_id"]].get("share_token"):
            print(f"[{index}/{len(cases)}] skip {case['case_id']}", flush=True)
            continue
        db = SessionLocal()
        t0 = time.perf_counter()
        try:
            result = generate_workout(
                db, None, payload_for(case, food_ids), persist=True, commit=True
            )
            token = result.get("share_token")
            plan_id = result.get("plan_id")
            plan = db.get(UserDailyPlan, plan_id) if plan_id else None
            insights = (plan.insights_json or {}) if plan else {}
            row = _row_from_case(
                case,
                sessions_actual=int(insights.get("sessions_per_week") or case["sessions"]),
                week_code=insights.get("week_code") or "",
                share_token=token,
                plan_id=plan_id,
            )
        except Exception as exc:
            db.rollback()
            row = _row_from_case(case, error=f"{type(exc).__name__}: {exc}")
            traceback.print_exc()
        finally:
            db.close()
        append_ckpt(row)
        done[case["case_id"]] = row
        print(
            f"[{index}/{len(cases)}] {case['case_id']} token={row.get('share_token')} "
            f"{time.perf_counter() - t0:.1f}s",
            flush=True,
        )
    ordered = [done[c["case_id"]] for c in cases if c["case_id"] in done]
    write_links(ordered)
    ok = sum(1 for row in ordered if row.get("share_token"))
    print(f"wrote {OUT} ok={ok}/{len(cases)}", flush=True)


if __name__ == "__main__":
    main()
