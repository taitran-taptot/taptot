"""Thông tin chung: metadata, thuật ngữ, tác nhân, hệ thống ngoài, phân hệ, kiến trúc."""

META = {
    "title": "TÀI LIỆU ĐẶC TẢ HỆ THỐNG",
    "subtitle": "Website TAPTOT – Nền tảng tập luyện và dinh dưỡng tại nhà",
    "version": "1.0",
    "date": "19/11/2026",
    "status": "Bản mô tả hiện trạng (as-is) theo mã nguồn",
    "source": "Kho mã vietfit-db: frontend Next.js (frontend/), backend FastAPI (api/), "
    "lược đồ PostgreSQL (schema/postgresql 001–059, tmp/taptot-schema-only.sql)",
}

REVISIONS = [
    ("1.0", "19/11/2026", "Khởi tạo tài liệu từ khảo sát mã nguồn hiện tại", "Nhóm phân tích"),
]

PURPOSE = [
    "Tài liệu mô tả đầy đủ nghiệp vụ và thiết kế của website TAPTOT đang vận hành, giúp người đọc "
    "(chủ sản phẩm, BA, lập trình viên, kiểm thử, vận hành) nắm được hệ thống làm gì, ai dùng, "
    "theo quy tắc nào và dữ liệu được tổ chức ra sao.",
    "Nội dung được tổng hợp trực tiếp từ mã nguồn tại thời điểm lập tài liệu (as-is). Các con số "
    "(giới hạn, ngưỡng, công thức) là giá trị đang chạy trong code, có ghi file nguồn để đối chiếu.",
    "Những điểm hệ thống đang chạy khác với kỳ vọng thông thường được gom vào Phụ lục A "
    "«Vấn đề tồn đọng» kèm mức độ và đề xuất, không trộn vào phần đặc tả.",
]

SCOPE_IN = [
    "Website công khai: trang chủ, giới thiệu, sinh lịch tập (Nhập môn, Thử thách 100 ngày), xem lịch chia sẻ.",
    "Kho nội dung: bài tập, thực phẩm, cách nấu món Việt, kiến thức, máy tính calo.",
    "Thương mại: cửa hàng dụng cụ, giỏ hàng, đặt hàng COD/chuyển khoản, tra cứu đơn, mã kích hoạt.",
    "Sự kiện: chống đẩy / plank qua camera để nhận vé giảm giá.",
    "Khu vực tài khoản cho HLV (huấn luyện viên), CTV (cộng tác viên) và Admin (quản trị).",
    "Thiết kế dữ liệu (PostgreSQL), giao diện API REST, yêu cầu phi chức năng, triển khai.",
]

SCOPE_OUT = [
    "Tài khoản người dùng cuối (khách hàng không có tài khoản; lịch gắn với liên kết chia sẻ).",
    "Đăng nhập mạng xã hội (OAuth) – có bảng dữ liệu nhưng chưa có API.",
    "Ứng dụng di động riêng, cổng thanh toán thẻ, tích hợp đơn vị vận chuyển.",
    "Nội dung chi tiết của từng văn bản pháp lý (đã có file docs/review/chinh-sach-va-nghiep-vu-2026-11-18.xlsx).",
]

REFERENCES = [
    ("README.md, api/README.md, deploy/README.md", "Hướng dẫn cài đặt, cấu trúc dự án, triển khai VPS"),
    ("schema/postgresql/001–059_*.sql", "Lịch sử migration lược đồ"),
    ("tmp/taptot-schema-only.sql", "Bản dump lược đồ hiện hành (nguồn từ điển dữ liệu)"),
    ("api/app/core/migrations/ensures.py", "DDL chạy lúc khởi động (ensure_*)"),
    ("docs/qa/*.md", "Kế hoạch và kịch bản kiểm thử"),
    ("docs/review/chinh-sach-va-nghiep-vu-2026-11-18.xlsx", "Đối chiếu chính sách pháp lý với nghiệp vụ"),
]

GLOSSARY = [
    ("TAPTOT", "Tên thương hiệu/website: nền tảng tập luyện tại nhà và dinh dưỡng cho người Việt."),
    ("Khách", "Người truy cập không đăng nhập. Được dùng toàn bộ phần công khai, sinh lịch, mua hàng."),
    ("HLV", "Tên gọi trên trang marketing (liên hệ, ảnh dịch vụ). Không còn là role đăng nhập; tài khoản cũ role hlv đã gộp vào CTV."),
    ("CTV", "Cộng tác viên (role ctv). Tài khoản do Admin tạo; lập kế hoạch cho học viên, template, bài tập riêng, và có một mã giảm giá riêng."),
    ("Admin", "Quản trị viên (role admin). Quản lý danh mục, đơn hàng, nội dung, tài khoản, tài chính."),
    ("Lịch / Lộ trình", "Kế hoạch tập luyện + ăn uống theo ngày (bảng user_daily_plans và các bảng con)."),
    ("Nhập môn", "Chương trình miễn phí 28 ngày, 3 buổi/tuần, ~35–45 phút; lịch cố định /lich/nhapmon."),
    ("Thử thách 100 ngày", "Chương trình trả phí 14 tuần, cá nhân hóa theo thể trạng, dụng cụ, trình độ, thực đơn."),
    ("Mã kích hoạt (mã quà tặng, sticker)", "Mã dạng TT-XXXX-XXXX in kèm sản phẩm; dùng một lần để mở khóa sinh lịch 100 ngày."),
    ("Bộ dụng cụ (kit)", "3 sản phẩm chuẩn: dây kháng lực, tạ đơn, xà đơn + vòng treo (500.000đ/bộ)."),
    ("Liên kết chia sẻ (share token)", "Chuỗi trong URL /lich/{token} cho phép bất kỳ ai có link xem lịch."),
    ("Template", "Lịch mẫu của HLV, dùng để sao chép nhanh thành lịch cho học viên."),
    ("Step-up (xác thực lại)", "Admin nhập lại mật khẩu để được phép ghi dữ liệu trong 10 phút."),
    ("Vé giảm giá sự kiện", "JWT ký số cấp sau khi hoàn thành chống đẩy/plank; dùng một lần khi đặt hàng, hạn 1 ngày."),
    ("Mã giảm giá CTV (promo code)", "Mã 4–32 ký tự gắn với một CTV, giảm theo % do Admin đặt."),
    ("COD", "Thanh toán khi nhận hàng."),
    ("SePay", "Dịch vụ theo dõi giao dịch ngân hàng, gọi webhook báo chuyển khoản đã vào tài khoản."),
    ("VietQR", "Chuẩn mã QR chuyển khoản liên ngân hàng; ảnh QR lấy từ img.vietqr.io."),
    ("Idempotency-Key", "Khóa chống đặt trùng: cùng khóa + cùng nội dung thì trả lại đơn cũ, không tạo đơn mới."),
    ("BMR / TDEE", "Năng lượng chuyển hóa cơ bản / tổng năng lượng tiêu hao mỗi ngày (kcal)."),
    ("Macro", "Ba nhóm dưỡng chất đa lượng: đạm (protein), tinh bột (carb), chất béo (fat)."),
    ("Split", "Cách chia nhóm cơ theo buổi trong tuần (UL, PPL, ULUL...)."),
    ("Deload", "Tuần giảm tải để phục hồi (tuần 4, 8, 14 của thử thách)."),
    ("RIR / RPE", "Số lần còn dư trước khi kiệt sức / mức gắng sức cảm nhận thang 1–10."),
    ("Turnstile", "Captcha của Cloudflare dùng cho chế độ sinh lịch miễn phí."),
    ("Rate limit", "Giới hạn số request theo IP trong cửa sổ 60 giây."),
]

ACTORS = [
    {
        "code": "A1",
        "name": "Khách (Guest)",
        "desc": "Người dùng ẩn danh. Không cần tài khoản để xem nội dung, sinh lịch, xem lịch qua liên kết, "
        "tham gia sự kiện, mua hàng và tra cứu đơn. Được nhận diện bằng cookie taptot_guest (400 ngày) "
        "và X-Device-Id cho chế độ miễn phí.",
        "access": "Toàn bộ trang công khai",
    },
    {
        "code": "A2",
        "name": "Huấn luyện viên (HLV)",
        "desc": "Tài khoản do Admin tạo. Tạo/sửa lịch cho học viên, quản lý template, thực đơn mẫu, "
        "bài tập riêng; được sửa thông tin bài tập/thực phẩm trong danh mục chung (có giới hạn ẩn/hiện).",
        "access": "/tai-khoan (tab Lịch của tôi, Bài tập của tôi, Đổi mật khẩu)",
    },
    {
        "code": "A3",
        "name": "Cộng tác viên (CTV)",
        "desc": "Tài khoản do Admin tạo, được gán một mã giảm giá cố định. Xem số đơn, doanh thu, "
        "chiết khấu của các đơn dùng mã mình.",
        "access": "/tai-khoan (tab Mã giảm giá, Đổi mật khẩu)",
    },
    {
        "code": "A4",
        "name": "Quản trị viên (Admin)",
        "desc": "Toàn quyền vận hành: danh mục bài tập/dụng cụ/thực phẩm/cách nấu/kiến thức, sản phẩm, "
        "đơn hàng, mã kích hoạt, CTV, HLV, nội dung web, văn bản pháp lý, lead tư vấn, thống kê tài chính. "
        "Thao tác ghi yêu cầu xác thực lại mật khẩu (step-up 10 phút).",
        "access": "/tai-khoan/quan-tri (14 tab)",
    },
    {
        "code": "S1",
        "name": "SePay (hệ thống)",
        "desc": "Gọi webhook POST /shop/payments/sepay khi có tiền vào tài khoản ngân hàng, để hệ thống "
        "tự đánh dấu đơn chuyển khoản là đã thanh toán.",
        "access": "Webhook có header Authorization: Apikey",
    },
]

EXTERNAL_SYSTEMS = [
    ("SePay", "Xác nhận thanh toán chuyển khoản", "Webhook HTTPS vào /api/v1/shop/payments/sepay, xác thực Apikey, đối chiếu mã đơn và số tiền", "SEPAY_WEBHOOK_API_KEY"),
    ("VietQR (img.vietqr.io)", "Sinh ảnh QR chuyển khoản", "URL ảnh chứa BIN ngân hàng, số tài khoản, số tiền, nội dung SEVQR TAPTOTXXXXX", "SHOP_BANK_BIN, SHOP_BANK_ACCOUNT, SHOP_BANK_ACCOUNT_NAME, SHOP_BANK_NAME"),
    ("Cloudflare Turnstile", "Chống bot cho sinh lịch miễn phí", "Xác minh captcha_token phía server, timeout 5 giây, lỗi thì chặn", "TURNSTILE_SECRET_KEY, TURNSTILE_VERIFY_URL"),
    ("Google Sheets (Apps Script)", "Đồng bộ góp ý và đơn hàng ra bảng tính", "POST JSON kèm secret, timeout 15 giây, lỗi chỉ ghi log", "FEEDBACK_SHEETS_WEBHOOK_URL/_SECRET, ORDER_SHEETS_WEBHOOK_URL/_SECRET"),
    ("Email (SMTP / Resend)", "Gửi link đặt lại mật khẩu", "SMTP STARTTLS cổng 587 hoặc Resend API; chế độ DEBUG chỉ in ra console", "EMAIL_PROVIDER, SMTP_*, RESEND_API_KEY"),
    ("MediaPipe (CDN jsDelivr/Google Storage)", "Nhận diện tư thế qua camera trong sự kiện", "Chạy hoàn toàn trên trình duyệt, không gửi hình ảnh về server", "—"),
    ("YouTube", "Video hướng dẫn trên trang chủ, shop, bài tập", "Nhúng iframe theo YouTube ID 11 ký tự", "Cấu hình trong site_page_media"),
    ("Redis (tùy chọn)", "Lưu bộ đếm rate limit và giới hạn sinh lịch miễn phí", "INCR + EXPIRE; không có thì dùng bộ nhớ trong tiến trình", "REDIS_URL"),
]

MODULES = [
    ("M01", "Sinh lịch tập", "Wizard /batdau: chọn hướng đi Nhập môn (miễn phí) hoặc Thử thách 100 ngày (cần mã kích hoạt); thu thập thể trạng, dụng cụ, trình độ, thời gian, thực đơn; bộ máy luật sinh lịch 14 tuần."),
    ("M02", "Xem & chia sẻ lịch", "Trang /lich/{token}: tổng quan, lịch tập, lịch ăn theo tuần; chi tiết bài tập có video; xuất PDF."),
    ("M03", "HLV quản lý lịch", "Tạo lịch trống/từ template, chỉnh sửa chi tiết từng ngày (bài tập, hiệp, nghỉ, RIR/RPE, bữa ăn), lưu template, khôi phục bản gốc, bài tập riêng, thực đơn mẫu."),
    ("M04", "Kho bài tập", "Tra cứu bài tập theo nhóm cơ (cây phân cấp), dụng cụ; xem hướng dẫn, video, lỗi thường gặp."),
    ("M05", "Kho thực phẩm & cách nấu", "Tra cứu thực phẩm Việt theo nhóm, dinh dưỡng /100g và /khẩu phần; bài cách nấu có nguyên liệu và dinh dưỡng món chín."),
    ("M06", "Kho kiến thức", "Bài viết kiến thức tập luyện/dinh dưỡng theo nhóm và cấp độ."),
    ("M07", "Máy tính calo", "Tính BMR, TDEE, calo mục tiêu và macro ngay trên trình duyệt."),
    ("M08", "Cửa hàng & đặt hàng", "Danh mục 3 bộ dụng cụ, giỏ hàng (khách lưu localStorage), đặt hàng có giảm giá, tra cứu đơn."),
    ("M09", "Thanh toán", "COD hoặc chuyển khoản VietQR; webhook SePay tự xác nhận."),
    ("M10", "Mã kích hoạt", "Sinh mã theo đơn hoặc theo lô, in bìa kích hoạt có QR, giữ chỗ – hoàn tất – hủy mã."),
    ("M11", "Sự kiện giảm giá", "Chống đẩy (0,2%/lần, tối đa 20%) hoặc plank 60 giây (10%) qua camera, cấp vé giảm giá."),
    ("M12", "Cộng tác viên", "Admin tạo CTV, gán mã và % giảm; CTV xem thống kê đơn dùng mã."),
    ("M13", "Quản trị", "Danh mục, sản phẩm, đơn hàng, thống kê tài chính, nội dung web, pháp lý, lead tư vấn, tạo HLV."),
    ("M14", "Xác thực & tài khoản", "Đăng nhập email/mật khẩu cho HLV/CTV/Admin, làm mới phiên, quên/đặt lại/đổi mật khẩu, step-up."),
    ("M15", "Góp ý & liên hệ HLV", "Form góp ý theo chủ đề và form đăng ký tư vấn HLV (lead)."),
    ("M16", "Nội dung trang & pháp lý", "Ảnh/video trang chủ, câu chuyện thành công, liên kết chân trang, 6 văn bản pháp lý có thể chỉnh sửa."),
]

ARCHITECTURE = {
    "overview": [
        "Hệ thống gồm 3 lớp: giao diện Next.js (React, App Router) chạy Node.js; API REST FastAPI (Python 3.13) "
        "và cơ sở dữ liệu PostgreSQL. Nginx đứng trước làm reverse proxy, TLS và cache /media.",
        "Trình duyệt chỉ gọi cùng domain: Next.js chuyển tiếp /api/v1/* và /media/* sang FastAPI "
        "(route proxy app/api/v1/[...path] và rewrites trong next.config.ts), giữ nguyên cookie phiên.",
        "Bộ máy sinh lịch là luật xác định (rule-based) viết bằng Python trong api/app/services/workout_generation; "
        "không gọi mô hình AI/LLM bên ngoài dù giao diện gọi là «AI».",
        "Lược đồ dữ liệu được tạo/cập nhật lúc API khởi động bằng khoảng 95 bước ensure_* idempotent chạy trong "
        "luồng nền; Alembic chỉ còn là marker.",
    ],
    "components": [
        ("Frontend web", "Next.js 16 (Turbopack), React, TypeScript", "frontend/", "Giao diện công khai, wizard, shop, khu vực tài khoản; kiểm tra quyền phía client; nhận diện tư thế bằng MediaPipe."),
        ("API backend", "FastAPI, SQLAlchemy, psycopg3, Pydantic", "api/app", "Nghiệp vụ, phân quyền, sinh lịch, shop, webhook, xuất PDF (fpdf2), ảnh bìa QR (Pillow, qrcode)."),
        ("Cơ sở dữ liệu", "PostgreSQL 16+ (pgcrypto)", "schema/postgresql, ensures.py", "41 bảng: tài khoản, danh mục, lịch, shop, nội dung."),
        ("Reverse proxy", "Nginx + Certbot", "deploy/nginx", "TLS, giới hạn body 12 MB, timeout API 180 giây, cache /media 1 giờ."),
        ("Tiến trình dịch vụ", "systemd (taptot-api, taptot-web)", "deploy/systemd", "Một tiến trình uvicorn tại 127.0.0.1:8000; Next.js tại cổng 3000."),
        ("Lưu trữ file", "Ổ đĩa cục bộ", "uploads/media, data/exports", "Ảnh/PDF tải lên công khai qua /media; file xuất PDF lưu nội bộ."),
        ("Bộ nhớ đệm (tùy chọn)", "Redis", "REDIS_URL", "Bộ đếm rate limit và giới hạn sinh lịch miễn phí."),
    ],
}

SECURITY_OVERVIEW = [
    ("Xác thực", "JWT HS256: access 30 phút (cookie taptot_access), refresh 7 ngày (cookie taptot_refresh, path /api/v1/auth, lưu hash SHA-256 trong auth_sessions, xoay vòng mỗi lần làm mới)."),
    ("Cookie", "HttpOnly, SameSite=Lax, Secure khi production. Chấp nhận thêm header Bearer."),
    ("Step-up Admin", "POST /auth/confirm-password cấp cookie taptot_admin 10 phút; mọi API ghi của Admin yêu cầu cookie này."),
    ("Mật khẩu", "8–128 ký tự, có ít nhất 1 chữ và 1 số; băm bcrypt. Đổi/đặt lại mật khẩu thu hồi toàn bộ phiên."),
    ("CSRF", "Request ghi có cookie phiên phải có Origin/Referer thuộc CORS_ORIGINS hoặc FRONTEND_URL, nếu không trả 403 code=csrf."),
    ("Header bảo mật", "nosniff, X-Frame-Options DENY, Referrer-Policy strict-origin-when-cross-origin, CSP default-src 'none' cho API, HSTS 1 năm khi HTTPS."),
    ("Kiểm tra khởi động", "Production bắt buộc SECRET_KEY ≥ 32 ký tự, không mặc định; DEBUG=false; CORS không chứa *."),
    ("Bảo vệ trường nhạy cảm", "CRUD chung không cho ghi password_hash, role, status, share_token, amount, plan_id..."),
]

ALGORITHM_SECTIONS = [
    (
        "Kiểm tra đầu vào",
        [
            "Tuổi 16–150; chiều cao 50–250 cm; cân nặng 20–400 kg; số buổi/tuần 2–7 (sau đó kẹp 2–6); "
            "thời lượng 30–60 phút, làm tròn về 45 hoặc 60; kinh nghiệm 1–3 (≥ 4 bị từ chối vì đang phát triển); "
            "kg/tuần 0,1–1,5; tối đa 30 món ăn.",
            "Chỉ chấp nhận 2 chế độ: familiarization (Nhập môn: ép 4 tuần × 3 buổi × 45 phút) và "
            "challenge_100_days (ép 14 tuần). Địa điểm luôn là «home»; dụng cụ chỉ thuộc 3 bộ kit.",
        ],
    ),
    (
        "Đánh giá năng lực",
        [
            "Mỗi bài kiểm tra (chống đẩy, squat, plank, hít xà, kéo, tạ đơn) chấm 0/1/2 theo ngưỡng; ví dụ chống đẩy "
            "nam (5, 15), nữ (3, 10); plank (20 giây, 60 giây).",
            "Điểm trung bình ≤ 0,75 là «yếu» → giảm 1 cấp hiệu dụng; ≥ 1,5 là «mạnh»; còn lại «ổn». "
            "Cấp 3 nhưng < 2 bài kiểm tra → khối lượng ×0,85.",
        ],
    ),
    (
        "Chọn split và chính sách buổi",
        [
            "Nam: 2 buổi UL, 3 PPL, 4 ULUL, 5 PPLUL, 6 PPLPPL. Nữ: 2 Lower-Upper, 3 LUL, 4 LPPL, 5 LULU + Cardio-Core, 6 L/U xen kẽ.",
            "Người mới hoặc yếu tối đa 5 buổi/tuần, còn lại 6; buổi ≥ 60 phút có cardio đều; mục tiêu giảm cân và "
            "≥ 45 phút có cardio kết thúc. Ưu tiên tập trung (tối đa 3 vùng) cộng +20 điểm khi chọn bài.",
        ],
    ),
    (
        "Ba giai đoạn 14 tuần",
        [
            "Tuần 1–4 tích lũy, 5–8 tăng cường, 9–14 chuyên biệt; tuần 4, 8, 14 là deload. Mỗi giai đoạn dựng tuần A/B, "
            "tránh lặp bài đã dùng; giai đoạn tăng cường giảm nghỉ bài chính còn 95% (tối thiểu 45 giây).",
            "Mỗi tuần qua chuỗi 13 bước hoàn thiện: lọc bài chính, ngân sách hiệp, bù ngày mỏng, kẹp thời lượng, đa dạng "
            "dụng cụ, sửa slot kéo/xà, sắp xếp, plank mở đầu, khởi động, phân hiệp thử thách, gắn mức tải dây/tạ.",
        ],
    ),
    (
        "Khối lượng tập theo tuần (hiệp/nhóm cơ: tối thiểu / mục tiêu / tối đa)",
        [
            "Cấp 1: ngực-lưng-đùi trước-hông 6/8/12; vai 6/8/12; tay trước 0/4/8; tay sau 0/2/6; core 0/4/8.",
            "Cấp 2: 6/9/14; vai 4/6/10; tay trước 0/3/6; tay sau 0/3/6; core 0/6/10.",
            "Cấp 3: 8/10/16; vai 4/8/12; tay trước 2/4/8; tay sau 2/4/8; core 0/6/12.",
            "Hệ số: yếu ×0,8, ổn ×1,0, mạnh ×1,1; nhóm cơ ưu tiên +2 vào mức tối đa. Buổi 45 phút: khởi động 5, chính 35, "
            "giãn cơ 5; buổi 60 phút: 5/40/10 kèm khối conditioning 10 phút.",
        ],
    ),
    (
        "Mục tiêu dinh dưỡng",
        [
            "BMR (Mifflin–St Jeor): nam = 10×kg + 6,25×cm − 5×tuổi + 5; nữ = 10×kg + 6,25×cm − 5×tuổi − 161.",
            "TDEE = BMR × hệ số vận động (1,2 / 1,375 / 1,55 / 1,725 / 1,9) + năng lượng tập "
            "(số buổi × phút × 5 MET × kg / 60 / 7).",
            "Điều chỉnh calo: giảm cân −kg_tuần×7700/7; tăng cân +kg_tuần×7700/7. Tốc độ giảm 0,5–1,0% cân nặng/tuần "
            "(mặc định 0,75%), tăng 0,25–0,75% (mặc định 0,5%).",
            "Kẹp: thâm hụt không thấp hơn max(BMR, 1200 kcal nữ / 1500 kcal nam); dư thừa không quá TDEE + 500.",
            "Macro: đạm 1,8 g/kg (giảm/giữ) hoặc 2,0 g/kg (tăng), trong 1,6–2,0 g/kg; béo ≥ max(0,7–0,9 g/kg, 20–22% kcal, "
            "35–40 g) và ≤ 30% kcal; phần còn lại là tinh bột. ≥ 1800 kcal: 4 bữa/ngày, ngược lại 3 bữa.",
        ],
    ),
    (
        "Bộ máy thực đơn",
        [
            "Nguồn món: món người dùng chọn (≥ 2 đạm, ≥ 2 tinh bột, ≥ 2 rau, tối đa 30) hoặc bộ mặc định tối đa 80 món có ảnh.",
            "Khớp calo ±10%, macro ±12%, tối đa 6 vòng điều chỉnh. Giới hạn khẩu phần: đạm 80–200 g, rau 100–200 g/bữa, "
            "dầu ô liu 5–28 g; món chế biến sẵn luôn 1 suất; tối đa 2 món mỗi vai trò mỗi bữa; có thực đơn riêng cho ngày nghỉ.",
            "Tuần deload khi giảm cân: 70% TDEE + 30% trung bình khối. Carb cycling (nếu bật): ngày tập ×1,18, ngày nghỉ ×0,82 "
            "khi giảm; ×1,08 / ×0,95 khi tăng. Tổng calo 7 ngày luôn bằng 7 × mục tiêu.",
        ],
    ),
]

DEPLOYMENT_NOTES = [
    "Môi trường production: VPS chạy nginx + systemd (không Docker), một tiến trình uvicorn; vì vậy rate limit, hàng đợi "
    "sinh lịch (tối đa 5 đồng thời, chờ 60 giây) và giới hạn ngày dùng bộ nhớ trong là toàn cục.",
    "Có sẵn docker-compose (PostgreSQL 16, API cổng 8080, Next.js, nginx + certbot) cho môi trường thay thế.",
    "Khởi động API: kiểm tra cấu hình bảo mật → tạo thư mục upload → chạy migration ensure_* trong luồng nền "
    "(cổng HTTP mở ngay để health check). Lỗi migration chỉ ghi log.",
    "Không có tác vụ định kỳ (cron/Celery). File xuất PDF, phiên hết hạn, khóa idempotency cũ không được dọn tự động.",
    "Sao lưu: dùng pg_dump (đã có các file tmp/taptot-*.sql); thư mục uploads/media cần sao lưu cùng database.",
]
