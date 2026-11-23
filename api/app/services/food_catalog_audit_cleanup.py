"""Apply food-catalog audit cleanup (zero-macro fish, units, dishes, prep).

Idempotent; safe to run on every startup after traditional-dish / catalog seeds.
"""

from __future__ import annotations

from app.services.food_energy import apply_energy_alignment_dict, apply_energy_alignment_food

__all__ = [
    "AUDIT_FOOD_MERGES",
    "NUTRIENT_100G_PATCHES",
    "PREP_STATE_PATCHES",
    "apply_energy_alignment_dict",
    "apply_energy_alignment_food",
    "correct_inflated_dish_serving",
    "scale_serving_from_100g",
    "serving_to_100g",
]

def _raw_ref(
    kcal: float,
    protein: float,
    carbs: float,
    fat: float,
    source_ref: str,
    serving_size: str = "100g",
) -> dict[str, float | str | None]:
    return {
        "kcal_100g": kcal,
        "protein_100g": protein,
        "carbs_100g": carbs,
        "fat_100g": fat,
        "serving_size": serving_size,
        "serving_grams": 100,
        "prep_state": "raw",
        "confidence": "reference",
        "source_ref": source_ref,
    }


# Per-100g patches (VN table / label truth). Keys are food slugs.
NUTRIENT_100G_PATCHES: dict[str, dict[str, float | str | None]] = {
    # Raw rows that differed >10% from every reference (audit 2026-11-20).
    # Published kcal is stored as-is. Startup does not rewrite it to 4-4-9.
    "luon-dong": _raw_ref(180, 18.4, 0.2, 11.7, "vn-fct:8038"),
    "hanh-tim-kho": _raw_ref(78.1, 2.5, 16.8, 0.1, "usda:170499"),
    "chuoi-su": _raw_ref(56, 0.9, 12.4, 0.3, "vn-fct:5006", "1 phần (~100g)"),
    "thit-tho": _raw_ref(158, 21.5, 0, 8.0, "vn-fct:7021"),
    "thit-cuu-nac": _raw_ref(134, 20.29, 0, 5.25, "usda:174307"),
    "thit-trau": _raw_ref(97, 20.4, 0.9, 1.4, "vn-fct:7023"),
    "ca-moi-song": _raw_ref(124, 17.5, 0, 6.0, "vn-fct:8015"),
    "long-heo": _raw_ref(167, 6.9, 0.8, 15.1, "vn-fct:7046"),
    "long-gia-khau-duoi-thu-linh": _raw_ref(167, 6.9, 0.8, 15.1, "vn-fct:7046"),
    "bi-heo": _raw_ref(118, 23.3, 0, 2.7, "vn-fct:7031"),
    "dau-phu-chac": _raw_ref(95, 10.9, 0.7, 5.4, "vn-fct:3025"),
    "com-dua-non": _raw_ref(40, 3.5, 2.6, 1.7, "vn-fct:3002"),
    "cai-xoan-kale": _raw_ref(42.8, 2.92, 4.42, 1.49, "usda:168421"),
    "ca-hoi-sockeye": _raw_ref(131, 22.25, 0, 4.69, "usda:173691"),
    "tuy-xuong-heo-phan-tuy-trang-trong-ong": _raw_ref(749, 2.3, 0, 82.2, "vn-fct:7062"),
    "ca-ngu-dai-duong": _raw_ref(102, 24.4, 0, 0.49, "usda:175159"),
    "tai-heo-tai-lon": _raw_ref(126, 21.0, 1.3, 4.1, "vn-fct:7054"),
    "than-noi-heo-than-chuot": _raw_ref(103.3, 20.95, 0, 2.17, "usda:168249"),
    # Severe deviations from the 2026-11-20 re-audit, plus ngao-hai-cui (same clam row).
    "long-non-pheo-non": _raw_ref(44, 7.2, 0.8, 1.3, "vn-fct:7047"),
    "sau-xanh": _raw_ref(19, 1.8, 3.0, 0, "vn-fct:4095"),
    # Carb includes 3.7 g fiber so 4-4-9 stays on the published 26 kcal.
    "cu-rieng": _raw_ref(26, 0.3, 6.2, 0, "vn-fct:13009"),
    "nghe-vang": _raw_ref(25, 1.1, 4.4, 0.3, "vn-fct:13007"),
    "tia-to": _raw_ref(25, 2.9, 3.4, 0, "vn-fct:4102"),
    "rau-ngot": _raw_ref(35, 5.3, 3.4, 0, "vn-fct:4086"),
    "duoi-bo": _raw_ref(137, 19.7, 0, 6.5, "vn-fct:7037"),
    "cha-lua": _raw_ref(136, 21.5, 0, 5.5, "vn-fct:7069"),
    "vu-sua-lo-ren": _raw_ref(42, 1.0, 9.4, 0, "vn-fct:5054"),
    "nam-rom": _raw_ref(57, 3.6, 3.4, 3.2, "vn-fct:4125"),
    "thanh-long-ruot-do": _raw_ref(40, 1.3, 8.7, 0, "vn-fct:5044"),
    "thanh-long-ruot-trang": _raw_ref(40, 1.3, 8.7, 0, "vn-fct:5044"),
    "kinh-gioi": _raw_ref(22, 2.7, 2.8, 0, "vn-fct:4077"),
    "trung-ga-lekima": _raw_ref(106, 4.3, 21.3, 0.4, "vn-fct:5045"),
    "chanh-ta": _raw_ref(24, 0.9, 4.5, 0.3, "vn-fct:5003"),
    "rau-day": _raw_ref(25, 2.8, 3.0, 0.3, "vn-fct:4070"),
    "ca-me-hoa-trang": _raw_ref(144, 15.4, 0, 9.1, "vn-fct:8014"),
    "ca-tre-tre-dong-lai": _raw_ref(173, 16.5, 0, 11.9, "vn-fct:8030"),
    "tep-riu-dong": _raw_ref(58, 11.7, 0, 1.2, "vn-fct:8049"),
    "bap-non-ngo-bao-tu": _raw_ref(40, 2.2, 7.4, 0.2, "vn-fct:4058"),
    # Bảng VN không có ngan; dùng thịt vịt (7028), món gần nhất.
    "thit-ngan": _raw_ref(267, 17.8, 0, 21.8, "vn-fct:7028"),
    "thit-vit-co-da": _raw_ref(267, 17.8, 0, 21.8, "vn-fct:7028"),
    "rau-mam-cu-cai": _raw_ref(52.4, 3.81, 3.6, 2.53, "usda:170095"),
    "hung-lui-hung-chanh": _raw_ref(53.4, 3.29, 8.41, 0.73, "usda:173475"),
    "ngao-trang-ngheu": _raw_ref(81.6, 14.67, 3.57, 0.96, "usda:174214"),
    "ngao-hai-cui-so-lua": _raw_ref(81.6, 14.67, 3.57, 0.96, "usda:174214"),
    "oc-huong": _raw_ref(130, 23.84, 7.76, 0.4, "usda:171983"),
    "tieu-den": _raw_ref(251, 10.39, 63.95, 3.26, "usda:170931"),
    "so-diep": _raw_ref(65.4, 12.06, 3.18, 0.49, "usda:174220"),
    "ma-dui-ga-con-da": _raw_ref(221, 16.52, 0.25, 16.61, "usda:172385"),
    "than-vai-bo-chuck-eye-ribeye-dau-vai": _raw_ref(227, 18.86, 0, 16.85, "usda:170834"),
    "thit-nong-bo-uc-bo-brisket": _raw_ref(253, 18.42, 0.56, 19.06, "usda:168664"),
    "mong-gio-heo-chan-gio-sau": _raw_ref(212, 23.16, 0, 12.59, "usda:167859"),
    "thit-ma-heo-nong-heo-jowl": _raw_ref(655, 6.38, 0, 69.61, "usda:168269"),
    # Remaining rows that were still over 10% (audit 2026-11-20, second pass).
    "bap-ngot": _raw_ref(86, 3.27, 18.7, 1.35, "usda:169998"),
    "bi-do-non-bi-bao-tu": _raw_ref(16, 1.21, 3.35, 0.18, "usda:170487"),
    "chanh-leo-chanh-day": _raw_ref(97, 2.2, 23.38, 0.7, "usda:169108"),
    "chom-chom": _raw_ref(72, 1.5, 16.4, 0, "vn-fct:5004"),
    "coc-non-coc-gia": _raw_ref(58, 1.8, 12.8, 0, "vn-fct:5043"),
    "dau-rong": _raw_ref(34, 1.9, 6.3, 0.1, "vn-fct:4032"),
    "diep-ca": _raw_ref(22, 2.9, 2.7, 0, "vn-fct:4071"),
    "gung-non": _raw_ref(80, 1.82, 17.77, 0.75, "usda:169231"),
    "khoai-lang-song": _raw_ref(119, 0.8, 28.5, 0.2, "vn-fct:2008"),
    "khoai-so": _raw_ref(112, 1.5, 26.46, 0.2, "usda:169308"),
    "me-chin": _raw_ref(239, 2.8, 62.5, 0.6, "usda:167763"),
    "me-chua": _raw_ref(239, 2.8, 62.5, 0.6, "usda:167763"),
    "mui-tau-ngo-gai": _raw_ref(25, 2.1, 2.4, 0.8, "vn-fct:4082"),
    "na-mang-cau-ta": _raw_ref(66, 1.6, 14.2, 0.3, "vn-fct:5034"),
    "rau-ma": _raw_ref(20, 3.2, 1.8, 0, "vn-fct:4079"),
    "rau-ram": _raw_ref(30, 4.7, 2.8, 0, "vn-fct:4088"),
    "sa": _raw_ref(99, 1.82, 25.31, 0.49, "usda:168573"),
    "sau-rieng": _raw_ref(147, 1.47, 27.09, 5.33, "usda:168192"),
    "toi-co-don": _raw_ref(121, 6.0, 23.0, 0.5, "vn-fct:4103"),
    "bap-bo-thong-thuong-bap-chan": _raw_ref(128, 21.75, 0, 3.85, "usda:169441"),
    "be-non-thui-rom-thit-be-ca-da": _raw_ref(144, 19.0, 0, 7.5, "vn-fct:7001"),
    "canh-ga-khuc-giua-mid-joint-wing": _raw_ref(191, 17.52, 0, 12.85, "usda:172390"),
    "canh-ga-nguyen-chiec-canh-tien": _raw_ref(191, 17.52, 0, 12.85, "usda:172390"),
    "cat-bo-than-bo": _raw_ref(99, 17.4, 0.29, 3.09, "usda:169449"),
    "dau-than-ngoai-bo-ribeye-nac-lung": _raw_ref(241, 18.69, 0.2, 18.43, "usda:173403"),
    "gan-bo-gan-chu-y-gan-trong": _raw_ref(124, 30.2, 0, 0.3, "vn-fct:7043"),
    "gau-gion-bo-gau-pho": _raw_ref(267, 17.65, 0.59, 20.98, "usda:169489"),
    "la-sach-bo-khan-long-tang-1": _raw_ref(97, 14.8, 0, 4.2, "vn-fct:7033"),
    "luoi-bo": _raw_ref(164, 13.6, 0.2, 12.1, "vn-fct:7044"),
    "nac-dam-lon-nac-dam-co": _raw_ref(186, 17.42, 0, 12.36, "usda:167849"),
    "nac-vai-heo-nac-vai-dau-gion": _raw_ref(148, 19.55, 0, 7.14, "usda:167845"),
    "suon-gia-lon-suon-cong-lon": _raw_ref(187, 17.9, 0, 12.8, "vn-fct:7053"),
    "suon-lon-song": _raw_ref(277, 15.47, 0, 23.4, "usda:167853"),
    "than-noi-bo-tenderloin-than-chuot": _raw_ref(158, 22.17, 0, 7.07, "usda:174762"),
    "thit-mong-bo-rump-topside": _raw_ref(140, 22.69, 0, 4.78, "usda:171820"),
    "thit-than-la-co-bo-flank-steak": _raw_ref(165, 21.22, 0, 8.29, "usda:169433"),
    "tim-bo": _raw_ref(112, 17.72, 0.14, 3.94, "usda:168625"),
    "to-ong-bo-da-day-to-ong-tang-2": _raw_ref(97, 14.8, 0, 4.2, "vn-fct:7033"),
    "uc-ga-con-da": _raw_ref(172, 20.85, 0, 9.25, "usda:171474"),
    "ca-dieu-hong": _raw_ref(96, 20.08, 0, 1.7, "usda:175176"),
    "ca-doi": _raw_ref(117, 19.35, 0, 3.79, "usda:175123"),
    "ca-du-lu-du": _raw_ref(104, 17.78, 0, 3.17, "usda:174192"),
    "ca-loc-ca-qua-song": _raw_ref(97, 18.2, 0, 2.7, "vn-fct:8022"),
    "ca-loc-qua-chuoi": _raw_ref(97, 18.2, 0, 2.7, "vn-fct:8022"),
    "ca-tam-da-lat-sa-pa": _raw_ref(105, 16.14, 0, 4.04, "usda:173701"),
    "ca-thac-lac-cha-ca": _raw_ref(71, 16.7, 0, 0.5, "vn-fct:8013"),
    "ca-tra-basa-phi-le": _raw_ref(119, 15.23, 0, 5.94, "usda:175165"),
    "ca-trach-dong": _raw_ref(110, 20.4, 0, 3.2, "vn-fct:8028"),
    "chach-dong": _raw_ref(110, 20.4, 0, 3.2, "vn-fct:8028"),
    "hau-sua": _raw_ref(81, 9.45, 4.95, 2.3, "usda:174219"),
    "muc-la": _raw_ref(92, 15.58, 3.08, 1.38, "usda:174223"),
    "muc-ong": _raw_ref(92, 15.58, 3.08, 1.38, "usda:174223"),
    "muc-trung-sim": _raw_ref(92, 15.58, 3.08, 1.38, "usda:174223"),
    "oc-mit-nhoi": _raw_ref(84, 11.9, 7.6, 0.7, "vn-fct:8043"),
    "oc-van-oc-da": _raw_ref(72, 12.2, 4.3, 0.7, "vn-fct:8044"),
    "tom-hum-bong-xanh": _raw_ref(112, 20.6, 2.43, 1.51, "usda:174211"),
    "vem-xanh": _raw_ref(86, 11.9, 3.69, 2.24, "usda:174216"),
    "banh-mi": _raw_ref(272, 10.75, 51.88, 2.42, "usda:172675"),
    "dau-hu-non": _raw_ref(61, 7.17, 1.18, 3.69, "usda:172449"),
    "mam-ruoc": _raw_ref(73, 14.8, 0, 1.5, "vn-fct:13011"),
    "mam-tom": _raw_ref(73, 14.8, 0, 1.5, "vn-fct:13011"),
    # Zero-macro sea fish → Bảng TPDD Việt Nam (approx. edible portion).
    "ca-bac-ma": {
        "kcal_100g": 106,
        "protein_100g": 19.8,
        "carbs_100g": 0,
        "fat_100g": 3.0,
        "serving_size": "100g",
        "serving_grams": 100,
        "prep_state": "raw",
        "confidence": "reference",
    },
    "ca-ho": {
        "kcal_100g": 98,
        "protein_100g": 19.5,
        "carbs_100g": 0,
        "fat_100g": 2.2,
        "serving_size": "100g",
        "serving_grams": 100,
        "prep_state": "raw",
        "confidence": "reference",
    },
    "ca-moi": _raw_ref(116, 22.1, 0, 3.1, "vn-fct:8017"),
    "ca-ngan": {
        "kcal_100g": 95,
        "protein_100g": 18.2,
        "carbs_100g": 0,
        "fat_100g": 2.0,
        "serving_size": "100g",
        "serving_grams": 100,
        "prep_state": "raw",
        "confidence": "reference",
    },
    "ca-nuc-bong": {
        "kcal_100g": 115,
        "protein_100g": 20.0,
        "carbs_100g": 0,
        "fat_100g": 3.5,
        "serving_size": "100g",
        "serving_grams": 100,
        "prep_state": "raw",
        "confidence": "reference",
    },
    # Label-style powder. Protein + carbs + fat stay under 100 g.
    "whey-protein-isolate": {
        "kcal_100g": 381.0,
        "protein_100g": 90.0,
        "carbs_100g": 3.0,
        "fat_100g": 1.0,
        "serving_size": "1 muỗng (~20g)",
        "serving_grams": 20,
        "prep_state": "processed",
        "confidence": "reference",
        "source_ref": "label:wpi-90",
    },
    "whey-protein-concentrate": {
        "kcal_100g": 397.0,
        "protein_100g": 80.0,
        "carbs_100g": 8.0,
        "fat_100g": 5.0,
        "serving_size": "1 muỗng (~20g)",
        "serving_grams": 20,
        "prep_state": "processed",
        "confidence": "reference",
        "source_ref": "label:wpc-80",
    },
    # Whole-egg row was 1 quả (~50g) stored as 100g.
    "trung-ga-ca-qua-song": {
        "kcal_100g": 143,
        "protein_100g": 12.6,
        "carbs_100g": 0.7,
        "fat_100g": 9.5,
        "serving_size": "1 quả (~50g)",
        "serving_grams": 50,
        "prep_state": "raw",
        "confidence": "reference",
    },
    # Yolk was 1 lòng đỏ (~17g) stored as 100g.
    "long-do-trung-ga": {
        "kcal_100g": 322,
        "protein_100g": 15.9,
        "carbs_100g": 3.6,
        "fat_100g": 26.5,
        "serving_size": "1 lòng đỏ (~17g)",
        "serving_grams": 17,
        "prep_state": "raw",
        "confidence": "reference",
    },
    # 1 chiếc nem (~45g) realistic fried spring roll (not inverse-scaled scoop).
    "nem-ran-cha-gio-chien": {
        "kcal_100g": 244,
        "protein_100g": 11.1,
        "carbs_100g": 20.0,
        "fat_100g": 14.4,
        "serving_size": "1 chiếc vừa (~45g)",
        "serving_grams": 45,
        "prep_state": "cooked",
        "confidence": "estimated",
    },
    # Macro mass slightly over 100g — soft rescale to physical limit.
    "banh-tet-nhan-thit-dau-xanh": {
        "kcal_100g": 500,
        "protein_100g": 13.1,
        "carbs_100g": 67.7,
        "fat_100g": 19.2,
        "serving_size": "1 khoanh (~150g)",
        "serving_grams": 150,
        "prep_state": "cooked",
        "confidence": "estimated",
    },
}

PREP_STATE_PATCHES = {
    "dau-phong": "cooked",
    "cha-trung": "cooked",
    "banh-trang": "processed",
}

# usda short slug → excel longer canonical slug (same 100g macros).
AUDIT_FOOD_MERGES = {
    "bi-ngoi": "bi-ngoi-xanh-zucchini",
    "cam": "cam-sanh",
    "chuoi": "chuoi-tieu-chuoi-tay",
    "le": "le-mac-cop",
    "nam-bao-ngu": "nam-bao-ngu-so",
    "nhan": "nhan-long",
    "nho": "nho-do-ninh-thuan",
    "quyt": "quyt-duong-quyt-tieu",
    "rau-chan-vit-cai-bo-xoi": "cai-bo-xoi-bina",
    "roi-man": "roi-man-do-an-phuoc",
    "tao": "tao-tay-envy-fuji",
    "vai": "vai-thieu-luc-ngan",
    "bo": "bo-sap",
    # Piece-as-100g egg row → reference whole egg.
    "trung-ga": "trung-ga-ca-qua-song",
}


def scale_serving_from_100g(
    *,
    kcal_100g: float,
    protein_100g: float,
    carbs_100g: float,
    fat_100g: float,
    serving_grams: float,
) -> dict[str, float | None]:
    scale = serving_grams / 100.0
    return {
        "calories": round(kcal_100g * scale, 2),
        "protein_g": round(protein_100g * scale, 2),
        "carbs_g": round(carbs_100g * scale, 2),
        "fat_g": round(fat_100g * scale, 2),
    }


def correct_inflated_dish_serving(
    *,
    calories: float,
    protein_g: float,
    carbs_g: float,
    fat_g: float,
    serving_grams: float,
) -> dict[str, float | None] | None:
    """Scale traditional bowls whose protein was ~3–4× clinical reality.

    Trigger on severe protein inflation (typical phở/bún errors), not on
    recipe-BOM meals that are merely calorie-dense (e.g. bún chả).
    Returns None when no correction needed.
    """
    # Only rewrite clearly absurd single-serving protein (phở/bún ~90–110g).
    # Leave recipe-BOM plates in the 45–70g band (e.g. cơm tấm sườn bì chả).
    if protein_g <= 70:
        return None

    # Anchor protein to a standard meat-noodle bowl (~28g from 70–100g meat).
    factor = 28.0 / protein_g
    cal = round(calories * factor, 1)
    p = round(protein_g * factor, 1)
    c = round(carbs_g * factor, 1)
    f = round(fat_g * factor, 1)

    # After protein scale, nudge calories into 450–650 if still extreme.
    if cal > 700:
        factor2 = 600.0 / cal
        cal = round(cal * factor2, 1)
        p = round(p * factor2, 1)
        c = round(c * factor2, 1)
        f = round(f * factor2, 1)
    elif serving_grams >= 350 and cal < 420:
        factor2 = 450.0 / cal if cal > 0 else 1.0
        cal = round(cal * factor2, 1)
        p = round(p * factor2, 1)
        c = round(c * factor2, 1)
        f = round(f * factor2, 1)

    if serving_grams >= 300 and f > 32:
        delta = f - 28.0
        f = 28.0
        cal = round(max(cal - 9.0 * delta, 0), 1)

    return {
        "calories": cal,
        "protein_g": p,
        "carbs_g": c,
        "fat_g": f,
    }


def serving_to_100g(
    *,
    calories: float,
    protein_g: float,
    carbs_g: float,
    fat_g: float,
    serving_grams: float,
) -> dict[str, float | None]:
    scale = 100.0 / serving_grams if serving_grams else 0.0
    return {
        "kcal_100g": round(calories * scale, 2),
        "protein_100g": round(protein_g * scale, 2),
        "carbs_100g": round(carbs_g * scale, 2),
        "fat_100g": round(fat_g * scale, 2),
    }
