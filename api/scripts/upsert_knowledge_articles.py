"""Upsert knowledge articles from markdown files, in the learning-path order."""

from __future__ import annotations

import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parents[1]
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.entities import KnowledgeArticle
from app.services.knowledge_slug_aliases import KNOWLEDGE_SLUG_ALIASES

ROOT = API_DIR / "app" / "data" / "knowledge"

ARTICLES = (
    {
        'slug': 'xac-dinh-muc-tieu-tap-luyen',
        'title_vi': 'Xác định mục tiêu tập luyện',
        'level': 'beginner',
        'sort_order': 0,
        'read_time_min': 6,
        'seo_description': 'Cách xác định một mục tiêu tập luyện thực tế, đo lường được trong 8–12 tuần cho người mới bắt đầu.',
        'file': 'xac-dinh-muc-tieu-tap-luyen.md',
    },
    {
        'slug': 'ban-do-cac-nhom-co-chinh',
        'title_vi': 'Bản đồ các nhóm cơ chính',
        'level': 'beginner',
        'sort_order': 1,
        'read_time_min': 8,
        'seo_description': 'Hiểu giải phẫu và vai trò sinh cơ học của 6 nhóm cơ lớn: Ngực, Lưng, Vai, Tay, Chân và Core giúp bạn tập đúng điểm mỏi.',
        'file': 'ban-do-cac-nhom-co-chinh.md',
    },
    {
        'slug': 'tu-dien-thuat-ngu-tap-luyen-cho-nguoi-moi',
        'title_vi': 'Từ điển thuật ngữ tập luyện cho người mới',
        'level': 'beginner',
        'sort_order': 2,
        'read_time_min': 9,
        'seo_description': 'Giải thích dễ hiểu Set, Rep, ROM, RIR, RPE, Volume, Intensity, Frequency và các thuật ngữ tập luyện thường gặp.',
        'file': 'tu-dien-thuat-ngu-tap-luyen-cho-nguoi-moi.md',
    },
    {
        'slug': 'mau-van-dong-va-cach-tang-giam-do-kho-bai-tap',
        'title_vi': 'Mẫu vận động và cách tăng, giảm độ khó bài tập',
        'level': 'beginner',
        'sort_order': 3,
        'read_time_min': 9,
        'seo_description': 'Hiểu squat, hinge, lunge, push, pull và core; biết cách chọn biến thể, tăng hoặc giảm độ khó an toàn.',
        'file': 'mau-van-dong-va-cach-tang-giam-do-kho-bai-tap.md',
    },
    {
        'slug': 'tap-tai-nha-chon-va-su-dung-dung-cu-an-toan',
        'title_vi': 'Tập tại nhà: chọn và sử dụng dụng cụ an toàn',
        'level': 'beginner',
        'sort_order': 4,
        'read_time_min': 9,
        'seo_description': 'Cách chọn dụng cụ tập tại nhà, kiểm tra điểm neo, chọn lực kháng và bố trí không gian tập an toàn.',
        'file': 'tap-tai-nha-chon-va-su-dung-dung-cu-an-toan.md',
    },
    {
        'slug': 'khoi-dong-va-van-dong-khop',
        'title_vi': 'Khởi động và vận động khớp',
        'level': 'beginner',
        'sort_order': 5,
        'read_time_min': 8,
        'seo_description': 'Quy trình khởi động 2 bước chuẩn khoa học: Tăng nhiệt độ mô và Kích hoạt tầm vận động khớp (Mobility) giúp phòng tránh chấn thương.',
        'file': 'khoi-dong-va-van-dong-khop.md',
    },
    {
        'slug': 'hit-tho-va-giu-than-vung-khi-tap',
        'title_vi': 'Hít thở và giữ thân vững khi tập',
        'level': 'beginner',
        'sort_order': 6,
        'read_time_min': 9,
        'seo_description': 'Hướng dẫn thở, siết thân mình và kiểm soát áp lực khi squat, hinge, đẩy, kéo và tập core; lưu ý an toàn cho người mới.',
        'file': 'hit-tho-va-giu-than-vung-khi-tap.md',
    },
    {
        'slug': 'ky-thuat-tap-dung-va-an-toan-cho-khop',
        'title_vi': 'Kỹ thuật tập đúng và an toàn cho khớp',
        'level': 'beginner',
        'sort_order': 7,
        'read_time_min': 9,
        'seo_description': 'Thế nào là một form tập chuẩn? Nguyên tắc giữ cột sống trung tính, quỹ đạo khớp và cách nén bụng (Bracing) để bảo vệ đĩa đệm.',
        'file': 'ky-thuat-tap-dung-va-an-toan-cho-khop.md',
    },
    {
        'slug': 'theo-doi-dau-va-dau-hieu-can-di-kham',
        'title_vi': 'Theo dõi đau và dấu hiệu cần đi khám',
        'level': 'beginner',
        'sort_order': 8,
        'read_time_min': 9,
        'seo_description': 'Quy trình dừng, đổi bài, theo dõi đau và nhận biết những dấu hiệu cần bác sĩ hoặc chuyên gia vật lý trị liệu.',
        'file': 'theo-doi-dau-va-dau-hieu-can-di-kham.md',
    },
    {
        'slug': 'cach-doc-lich-tap-va-quy-uoc-buoi-tap',
        'title_vi': 'Cách đọc lịch tập và quy ước buổi tập',
        'level': 'beginner',
        'sort_order': 9,
        'read_time_min': 9,
        'seo_description': 'Hướng dẫn chi tiết cách đọc lịch tập TAPTOT: Hiệp (Set), Số cái (Rep), Thời gian nghỉ (Rest) và thứ tự thực hiện chuẩn xác.',
        'file': 'cach-doc-lich-tap-va-quy-uoc-buoi-tap.md',
    },
    {
        'slug': 'ba-nut-chinh-tap-bao-nhieu-nang-the-nao-may-lan-mot-tuan',
        'title_vi': 'Ba nút chỉnh: tập bao nhiêu, nặng thế nào, mấy lần một tuần',
        'level': 'beginner',
        'sort_order': 10,
        'read_time_min': 9,
        'seo_description': 'Làm chủ 3 biến số quan trọng nhất của giáo án tập luyện: Khối lượng, Độ nặng và Tần suất giúp bạn tiến bộ bền vững không kiệt sức.',
        'file': 'ba-nut-chinh-tap-bao-nhieu-nang-the-nao-may-lan-mot-tuan.md',
    },
    {
        'slug': 'tap-kho-hon-tung-chut-mot',
        'title_vi': 'Tập khó hơn từng chút một',
        'level': 'beginner',
        'sort_order': 11,
        'read_time_min': 9,
        'seo_description': 'Hiểu bản chất của Quá tải lũy tiến: Làm thế nào để cơ bắp liên tục thích nghi và phát triển qua từng tuần mà không cần tăng tạ ẩu.',
        'file': 'tap-kho-hon-tung-chut-mot.md',
    },
    {
        'slug': 'theo-doi-tien-bo-va-nhat-ky-tap-luyen',
        'title_vi': 'Theo dõi tiến bộ và nhật ký tập luyện',
        'level': 'beginner',
        'sort_order': 12,
        'read_time_min': 9,
        'seo_description': 'Hướng dẫn ghi nhật ký tập, theo dõi mức tạ, reps, RIR, cân nặng và vòng eo để biết khi nào cần điều chỉnh giáo án.',
        'file': 'theo-doi-tien-bo-va-nhat-ky-tap-luyen.md',
    },
    {
        'slug': 'moi-co-sau-tap-va-dau-can-dung',
        'title_vi': 'Mỏi cơ sau tập và đau cần dừng',
        'level': 'beginner',
        'sort_order': 13,
        'read_time_min': 8,
        'seo_description': 'Làm sao biết mình đang mỏi cơ phát triển bình thường hay đã bị chấn thương khớp? Dấu hiệu cảnh báo nguy hiểm và quy tắc xử lý an toàn.',
        'file': 'moi-co-sau-tap-va-dau-can-dung.md',
    },
    {
        'slug': 'phuc-hoi-giac-ngu-va-tien-bo',
        'title_vi': 'Phục hồi, giấc ngủ và tiến bộ',
        'level': 'beginner',
        'sort_order': 14,
        'read_time_min': 9,
        'seo_description': 'Cơ bắp phát triển khi bạn ngủ, không phải khi bạn tập. Tìm hiểu khoa học về giấc ngủ, hormone tăng trưởng GH và phục hồi chủ động.',
        'file': 'phuc-hoi-giac-ngu-va-tien-bo.md',
    },
    {
        'slug': 'tuan-xa-tai-nhe-deload-cho-nguoi-moi',
        'title_vi': 'Tuần xả tải nhẹ (Deload) cho người mới',
        'level': 'beginner',
        'sort_order': 15,
        'read_time_min': 8,
        'seo_description': 'Hiểu đúng về Deload: Tuần tập nhẹ có chủ đích giúp gân khớp và hệ thần kinh hồi phục trọn vẹn để bứt phá giai đoạn tiếp theo.',
        'file': 'tuan-xa-tai-nhe-deload-cho-nguoi-moi.md',
    },
    {
        'slug': 'nhung-sai-lam-pho-bien-khi-moi-bat-dau-tap-luyen',
        'title_vi': 'Những sai lầm phổ biến khi mới bắt đầu tập luyện',
        'level': 'beginner',
        'sort_order': 16,
        'read_time_min': 10,
        'seo_description': 'Nhận diện các lỗi thường gặp khi mới tập: quá tải, đổi lịch liên tục, tập đến thất bại và kỳ vọng kết quả quá nhanh.',
        'file': 'nhung-sai-lam-pho-bien-khi-moi-bat-dau-tap-luyen.md',
    },
    {
        'slug': 'nang-luong-va-can-nang-an-thieu-an-vua-an-nhieu-hon',
        'title_vi': 'Năng lượng và cân nặng: ăn thiếu, ăn vừa, ăn nhiều hơn',
        'level': 'beginner',
        'sort_order': 17,
        'read_time_min': 10,
        'seo_description': 'Hiểu bản chất của Calo: Cách kiểm soát năng lượng nạp vào và tiêu hao để tăng cơ hoặc giảm mỡ hiệu quả mà không cần nhịn ăn cực đoan.',
        'file': 'nang-luong-va-can-nang-an-thieu-an-vua-an-nhieu-hon.md',
    },
    {
        'slug': 'cach-uoc-luong-calo-co-the-dot-moi-ngay',
        'title_vi': 'Cách ước lượng calo cơ thể đốt mỗi ngày',
        'level': 'beginner',
        'sort_order': 18,
        'read_time_min': 10,
        'seo_description': 'Hiểu cấu trúc của TDEE (BMR, NEAT, EAT, TEF) và cách chọn hệ số vận động trung thực để không bị tính thừa calo.',
        'file': 'cach-uoc-luong-calo-co-the-dot-moi-ngay.md',
    },
    {
        'slug': 'dam-tinh-bot-va-chat-beo',
        'title_vi': 'Đạm, tinh bột và chất béo',
        'level': 'beginner',
        'sort_order': 19,
        'read_time_min': 10,
        'seo_description': 'Hiểu đúng vai trò của Protein, Carb và Fat trong thể hình. Cách phân bổ macro theo đĩa ăn người Việt không cần cân tiểu ly phức tạp.',
        'file': 'dam-tinh-bot-va-chat-beo.md',
    },
    {
        'slug': 'uoc-luong-khau-phan-va-an-uong-thuc-te',
        'title_vi': 'Ước lượng khẩu phần và ăn uống thực tế',
        'level': 'beginner',
        'sort_order': 20,
        'read_time_min': 10,
        'seo_description': 'Học cách ước lượng protein, tinh bột, chất béo và khẩu phần bằng bàn tay; áp dụng khi ăn cơm nhà hoặc ăn ngoài.',
        'file': 'uoc-luong-khau-phan-va-an-uong-thuc-te.md',
    },
    {
        'slug': 'nuoc-dien-giai-va-ruou-bia-khi-tap-luyen',
        'title_vi': 'Nước, điện giải và rượu bia khi tập luyện',
        'level': 'beginner',
        'sort_order': 21,
        'read_time_min': 9,
        'seo_description': 'Hướng dẫn uống nước, dùng điện giải theo nhu cầu và hiểu ảnh hưởng của rượu bia đến hiệu suất, giấc ngủ và phục hồi.',
        'file': 'nuoc-dien-giai-va-ruou-bia-khi-tap-luyen.md',
    },
    {
        'slug': 'bai-tim-mach-cho-suc-khoe-va-giam-mo',
        'title_vi': 'Bài tim mạch cho sức khỏe và giảm mỡ',
        'level': 'beginner',
        'sort_order': 22,
        'read_time_min': 10,
        'seo_description': 'Cách bắt đầu cardio, nhận biết cường độ và kết hợp với tập sức mạnh để cải thiện sức khỏe, hỗ trợ giảm mỡ.',
        'file': 'bai-tim-mach-cho-suc-khoe-va-giam-mo.md',
    },
    {
        'slug': 'thuc-pham-bo-sung-theo-muc-do-bang-chung',
        'title_vi': 'Thực phẩm bổ sung theo mức độ bằng chứng',
        'level': 'beginner',
        'sort_order': 23,
        'read_time_min': 11,
        'seo_description': 'Hiểu đúng creatine, caffeine, protein powder, vitamin và những sản phẩm bị quảng cáo quá mức.',
        'file': 'thuc-pham-bo-sung-theo-muc-do-bang-chung.md',
    },
    {
        'slug': 'lam-bai-kho-hon-khi-da-khong-tang-ta-moi-tuan',
        'title_vi': 'Làm bài khó hơn khi đã không tăng tạ mỗi tuần',
        'level': 'intermediate',
        'sort_order': 24,
        'read_time_min': 10,
        'seo_description': 'Khi không còn tăng tạ mỗi tuần, vẫn có cách làm bài khó hơn mà không cần thêm đĩa tạ.',
        'file': 'lam-bai-kho-hon-khi-da-khong-tang-ta-moi-tuan.md',
    },
    {
        'slug': 'hiep-nay-con-nang-den-muc-nao',
        'title_vi': 'Hiệp này còn nặng đến mức nào?',
        'level': 'intermediate',
        'sort_order': 25,
        'read_time_min': 10,
        'seo_description': 'Cách biết một hiệp còn làm thêm được mấy cái đúng, và khi nào nên giảm hoặc thêm tạ.',
        'file': 'hiep-nay-con-nang-den-muc-nao.md',
    },
    {
        'slug': 'moi-nhom-co-tap-bao-nhieu-hiep-mot-tuan',
        'title_vi': 'Mỗi nhóm cơ tập bao nhiêu hiệp một tuần?',
        'level': 'intermediate',
        'sort_order': 26,
        'read_time_min': 10,
        'seo_description': 'Cách đếm số hiệp cho từng vùng cơ, kể cả phần việc cơ đó làm phụ trong bài khác.',
        'file': 'moi-nhom-co-tap-bao-nhieu-hiep-mot-tuan.md',
    },
    {
        'slug': 'khi-nao-nen-tap-nhe-mot-tuan',
        'title_vi': 'Khi nào nên tập nhẹ một tuần?',
        'level': 'intermediate',
        'sort_order': 27,
        'read_time_min': 9,
        'seo_description': 'Dấu hiệu nên giảm lịch, và hai cách tập nhẹ mà không bỏ buổi.',
        'file': 'khi-nao-nen-tap-nhe-mot-tuan.md',
    },
    {
        'slug': 'chia-lich-thanh-tung-giai-doan',
        'title_vi': 'Chia lịch thành từng giai đoạn',
        'level': 'intermediate',
        'sort_order': 28,
        'read_time_min': 10,
        'seo_description': 'Vì sao không tập một kiểu quanh năm, và hai cách xếp tuần dễ làm.',
        'file': 'chia-lich-thanh-tung-giai-doan.md',
    },
    {
        'slug': 'cam-co-dang-lam-viec-va-nhip-nang-ha',
        'title_vi': 'Cảm cơ đang làm việc và nhịp nâng hạ',
        'level': 'intermediate',
        'sort_order': 29,
        'read_time_min': 9,
        'seo_description': 'Cách chú ý đúng cơ khi tập, và vì sao nên hạ tạ có kiểm soát.',
        'file': 'cam-co-dang-lam-viec-va-nhip-nang-ha.md',
    },
    {
        'slug': 'ba-cach-tap-day-hon-khi-it-thoi-gian',
        'title_vi': 'Ba cách tập dày hơn khi ít thời gian',
        'level': 'intermediate',
        'sort_order': 30,
        'read_time_min': 9,
        'seo_description': 'Hạ tạ rồi làm tiếp, nối hai bài, và nghỉ rất ngắn. Dùng ít và ở máy cho an toàn.',
        'file': 'ba-cach-tap-day-hon-khi-it-thoi-gian.md',
    },
    {
        'slug': 'ngay-tap-an-nhieu-tinh-bot-hon-ngay-nghi',
        'title_vi': 'Ngày tập ăn nhiều tinh bột hơn ngày nghỉ',
        'level': 'intermediate',
        'sort_order': 31,
        'read_time_min': 10,
        'seo_description': 'Cách ăn nhiều cơm vào ngày tập nặng và bớt cơm vào ngày nghỉ, mà vẫn nhìn tổng cả tuần.',
        'file': 'ngay-tap-an-nhieu-tinh-bot-hon-ngay-nghi.md',
    },
    {
        'slug': 'ngay-an-du-va-tuan-nghi-siet-khi-dang-giam-mo',
        'title_vi': 'Ngày ăn đủ và tuần nghỉ siết khi đang giảm mỡ',
        'level': 'intermediate',
        'sort_order': 32,
        'read_time_min': 11,
        'seo_description': 'Khi đang giảm mỡ lâu, cách ăn gần mức giữ cân một hoặc vài ngày mà không biến thành ngày ăn thả.',
        'file': 'ngay-an-du-va-tuan-nghi-siet-khi-dang-giam-mo.md',
    },
)

def upsert() -> None:
    db = SessionLocal()
    try:
        for spec in ARTICLES:
            path = ROOT / spec["file"]
            content = path.read_text(encoding="utf-8").strip() + "\n"
            row = db.scalar(select(KnowledgeArticle).where(KnowledgeArticle.slug == spec["slug"]))
            if row is None:
                for old, new in KNOWLEDGE_SLUG_ALIASES.items():
                    if new == spec["slug"]:
                        row = db.scalar(select(KnowledgeArticle).where(KnowledgeArticle.slug == old))
                        if row is not None:
                            row.slug = new
                            break
            if row is None:
                row = KnowledgeArticle(slug=spec["slug"], is_published=True)
                db.add(row)
            row.title_vi = spec["title_vi"]
            row.content_md = content
            row.sort_order = spec["sort_order"]
            row.read_time_min = spec["read_time_min"]
            row.seo_description = spec["seo_description"]
            row.is_published = True
            print(f"upsert {spec['slug']}")
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    upsert()
