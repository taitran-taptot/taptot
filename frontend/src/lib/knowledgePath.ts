export type KnowledgeReadWhen = "before" | "when-needed" | "experienced";

export type KnowledgeStage = {
  key: string;
  title: string;
  slugs: string[];
};

export type KnowledgePath = {
  key: string;
  index: string;
  title: string;
  subtitle: string;
  readWhen: KnowledgeReadWhen;
  stages: KnowledgeStage[];
};

export const KNOWLEDGE_PATHS: KnowledgePath[] = [
  {
    key: "nen-tang",
    index: "01",
    title: "Nền tảng tập luyện",
    subtitle: "Hiểu cơ thể, dụng cụ và kỹ thuật",
    readWhen: "before",
    stages: [
      {
        key: "chuan-bi",
        title: "Hiểu cơ thể và chuẩn bị tập luyện",
        slugs: [
          "xac-dinh-muc-tieu-tap-luyen",
          "ban-do-cac-nhom-co-chinh",
          "tu-dien-thuat-ngu-tap-luyen-cho-nguoi-moi",
          "mau-van-dong-va-cach-tang-giam-do-kho-bai-tap",
          "tap-tai-nha-chon-va-su-dung-dung-cu-an-toan",
        ],
      },
      {
        key: "ky-thuat",
        title: "Học cách thực hiện bài tập",
        slugs: [
          "khoi-dong-va-van-dong-khop",
          "hit-tho-va-giu-than-vung-khi-tap",
          "ky-thuat-tap-dung-va-an-toan-cho-khop",
          "theo-doi-dau-va-dau-hieu-can-di-kham",
          "cach-doc-lich-tap-va-quy-uoc-buoi-tap",
        ],
      },
    ],
  },
  {
    key: "lich-tap",
    index: "02",
    title: "Xây dựng lịch tập",
    subtitle: "Tập bao nhiêu, nặng thế nào, tiến bộ ra sao",
    readWhen: "when-needed",
    stages: [
      {
        key: "chuong-trinh",
        title: "Xây dựng và phát triển chương trình tập",
        slugs: [
          "ba-nut-chinh-tap-bao-nhieu-nang-the-nao-may-lan-mot-tuan",
          "tap-kho-hon-tung-chut-mot",
          "theo-doi-tien-bo-va-nhat-ky-tap-luyen",
          "moi-co-sau-tap-va-dau-can-dung",
          "phuc-hoi-giac-ngu-va-tien-bo",
          "tuan-xa-tai-nhe-deload-cho-nguoi-moi",
          "nhung-sai-lam-pho-bien-khi-moi-bat-dau-tap-luyen",
        ],
      },
    ],
  },
  {
    key: "dinh-duong",
    index: "03",
    title: "Dinh dưỡng và phục hồi",
    subtitle: "Ăn bao nhiêu, ngủ thế nào, tim mạch ra sao",
    readWhen: "when-needed",
    stages: [
      {
        key: "an-uong",
        title: "Dinh dưỡng và thể lực",
        slugs: [
          "nang-luong-va-can-nang-an-thieu-an-vua-an-nhieu-hon",
          "cach-uoc-luong-calo-co-the-dot-moi-ngay",
          "dam-tinh-bot-va-chat-beo",
          "uoc-luong-khau-phan-va-an-uong-thuc-te",
          "nuoc-dien-giai-va-ruou-bia-khi-tap-luyen",
          "bai-tim-mach-cho-suc-khoe-va-giam-mo",
          "thuc-pham-bo-sung-theo-muc-do-bang-chung",
        ],
      },
    ],
  },
  {
    key: "toi-uu",
    index: "04",
    title: "Tối ưu hóa tập luyện",
    subtitle: "Chỉnh lịch bằng lời dễ hiểu",
    readWhen: "experienced",
    stages: [
      {
        key: "trung-cap",
        title: "Chỉnh lịch cho dễ hiểu",
        slugs: [
          "lam-bai-kho-hon-khi-da-khong-tang-ta-moi-tuan",
          "hiep-nay-con-nang-den-muc-nao",
          "moi-nhom-co-tap-bao-nhieu-hiep-mot-tuan",
          "khi-nao-nen-tap-nhe-mot-tuan",
          "chia-lich-thanh-tung-giai-doan",
          "cam-co-dang-lam-viec-va-nhip-nang-ha",
          "ba-cach-tap-day-hon-khi-it-thoi-gian",
          "ngay-tap-an-nhieu-tinh-bot-hon-ngay-nghi",
          "ngay-an-du-va-tuan-nghi-siet-khi-dang-giam-mo",
        ],
      },
    ],
  },
];

/** Drop a leading lesson code such as "1.9 — " so the reader only sees the name. */
export function articleTitleWithoutCode(title: string) {
  return title.replace(/^\s*\d+\.\d+\s*[—–-]\s*/, "").trim();
}

export function pathForSlug(slug: string | null) {
  if (!slug) return null;
  return KNOWLEDGE_PATHS.find((path) => path.stages.some((stage) => stage.slugs.includes(slug))) ?? null;
}
