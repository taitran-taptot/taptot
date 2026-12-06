import { apiFetch } from "./http";
import { mediaUrl, storedMediaPath } from "./labels";
import {
  CONTACT_EMAIL,
  CONTACT_FACEBOOK,
  CONTACT_PHONE_HREF,
  CONTACT_TIKTOK,
} from "./brand";

export const DEFAULT_YOUTUBE_ID = "EngW7tLk6R8";
export const SUCCESS_STORY_COUNT = 7;
export const DEFAULT_SUCCESS_LOGO = "/brand/taptot-logo-vuong.png";

export type SuccessStory = {
  image_url: string;
  logo_url: string;
  name: string;
  occupation: string;
  quote: string;
};

const SAMPLE_PEOPLE: Array<Pick<SuccessStory, "name" | "occupation" | "quote">> = [
  { name: "Lan Phương", occupation: "Nhân viên văn phòng", quote: "Lịch vừa sức nên tôi đi hết 100 ngày." },
  { name: "Minh Khoa", occupation: "Kỹ sư", quote: "Tập ở nhà vẫn thấy người chắc hơn từng tuần." },
  { name: "Hà My", occupation: "Giáo viên", quote: "Vẫn ăn món quen mà cân nặng giảm đều." },
  { name: "Quốc Bảo", occupation: "Tài xế", quote: "Đau lưng đỡ hẳn sau khi tập đúng cách." },
  { name: "Thu Trang", occupation: "Mẹ bỉm sữa", quote: "Mỗi buổi khoảng 30 phút, tôi vẫn theo được." },
  { name: "Đức Anh", occupation: "Sinh viên", quote: "Nhìn nhật ký mới thấy mình tiến bộ rõ." },
  { name: "Ngọc Anh", occupation: "Chủ quán", quote: "Không cần phòng gym vẫn hoàn thành lịch." },
];

export type PageHeader = {
  title: string;
  subtitle: string;
  image_url: string;
};

export const PAGE_HEADER_ORDER = [
  "home",
  "about",
  "shop",
  "events",
  "challenge",
  "start",
  "foods",
  "cooking",
  "exercises",
  "knowledge",
  "calories",
  "feedback",
  "faq",
  "contact",
] as const;

export type PageHeaderKey = (typeof PAGE_HEADER_ORDER)[number];

export const PAGE_HEADER_DEFAULTS: Record<PageHeaderKey, PageHeader> = {
  home: {
    title: "mang thói quen sống lành mạnh đến cho bạn.",
    subtitle: "Vì sức khỏe cộng đồng, TAPTOT cung cấp dịch vụ giúp bạn sống khỏe hơn mỗi ngày.",
    image_url: "",
  },
  about: {
    title: "TẬP TỐT • ĂN TỐT • SỐNG TỐT",
    subtitle: "Mang lối sống lành mạnh đến cho bạn.",
    image_url: "/hero-gym.jpg",
  },
  shop: { title: "DỤNG CỤ", subtitle: "", image_url: "" },
  events: { title: "SỰ KIỆN", subtitle: "", image_url: "" },
  challenge: { title: "THỬ THÁCH 100 NGÀY", subtitle: "", image_url: "" },
  start: { title: "Bắt đầu", subtitle: "", image_url: "" },
  foods: {
    title: "Kho thực phẩm Việt",
    subtitle:
      "Công thức và mẹo nấu từ kho thực phẩm TAPTOT chỉ mang tính tham khảo. Không thay thế tư vấn dinh dưỡng hay y tế.",
    image_url: "",
  },
  cooking: {
    title: "Cách nấu món ăn ngon",
    subtitle:
      "Ảnh, công thức và mẹo nấu từ kho thực phẩm TAPTOT chỉ mang tính tham khảo. Không thay thế tư vấn dinh dưỡng hay y tế.",
    image_url: "",
  },
  exercises: {
    title: "Kho bài tập",
    subtitle:
      "Mọi video hướng dẫn trên kho bài tập của TAPTOT chỉ nhằm mục đích chia sẻ, hỗ trợ người xem nhằm nâng cao sức khỏe cộng đồng.",
    image_url: "",
  },
  knowledge: {
    title: "Kho kiến thức",
    subtitle:
      "Mọi thông tin, bài viết trên kho kiến thức của TAPTOT chỉ nhằm mục đích chia sẻ kiến thức, tham khảo và nâng cao sức khỏe cộng đồng.",
    image_url: "",
  },
  calories: { title: "TÍNH CALO", subtitle: "", image_url: "" },
  feedback: { title: "GÓP Ý", subtitle: "", image_url: "" },
  faq: { title: "CÂU HỎI THƯỜNG GẶP", subtitle: "", image_url: "" },
  contact: { title: "LIÊN HỆ", subtitle: "", image_url: "" },
};

export type CopyCard = { title: string; description: string; cta: string };
export type AboutSection = { title: string; body: string };
export type AboutPerson = { role: string; name: string; bio: string };
export type EventCardCopy = { title: string; summary: string; reward: string; visible: boolean };
export type EventRules = {
  heading: string;
  prep: string;
  start: string;
  camera_title: string;
  camera: string[];
};
export type SiteCopy = {
  home: {
    offer_title: string;
    offer_primary: string;
    offer_badge: string;
    offer_blurb: string;
    offer_secondary: string;
    steps: CopyCard[];
    why: CopyCard[];
    closing_title: string;
    closing_cta: string;
  };
  about: { sections: AboutSection[]; people: AboutPerson[] };
  contact: { kicker: string; name: string; role: string; bio: string };
  shop: { guide_title: string; video_caption: string; catalog_title: string; steps: CopyCard[] };
  events: {
    cards: EventCardCopy[];
    pushup: EventRules & { idle: string };
    plank: EventRules & { form: string };
  };
  challenge: {
    why_title: string;
    why_body: string;
    phases_heading: string;
    phases: Array<{ weeks: string; title: string; description: string }>;
    benefits_heading: string;
    benefits: Array<{ title: string; description: string }>;
    who_heading: string;
    who: string[];
  };
  nav: {
    start: string;
    about: string;
    shop: string;
    explore: string;
    explore_exercises: string;
    explore_foods: string;
    explore_knowledge: string;
    community: string;
    community_trainer: string;
    community_events: string;
    community_challenge: string;
    community_calories: string;
    community_feedback: string;
    community_faq: string;
  };
  footer: { phone: string; email: string; facebook: string; tiktok: string };
};

export const SITE_COPY_DEFAULTS: SiteCopy = {
  home: {
    offer_title: "Nhận lịch tập 100 ngày thử thách thay đổi bản thân trị giá 999k miễn phí",
    offer_primary: "Xem dụng cụ và nhận lịch tập",
    offer_badge: "Sự kiện đặc biệt",
    offer_blurb: "Thử sức với thử thách Plank để nhận ưu đãi giảm giá khi mua dụng cụ.",
    offer_secondary: "Thử sức ngay",
    steps: [
      {
        title: "Lộ trình",
        description: "TAPTOT cung cấp kiến thức, lộ trình lịch tập và chế độ ăn linh hoạt phù hợp cho người mới từ con số 0.",
        cta: "Xem lộ trình",
      },
      {
        title: "Dụng cụ",
        description: "Dụng cụ của TAPTOT giúp buổi tập của bạn hiệu quả và đa dạng hơn.",
        cta: "Mua dụng cụ",
      },
      {
        title: "Huấn luyện viên",
        description: "TAPTOT kết hợp cùng HLV chuyên nghiệp hỗ trợ bạn tiến tới những mục tiêu cao hơn, không chỉ đơn giản là khỏe hơn, đẹp hơn.",
        cta: "Liên hệ HLV",
      },
    ],
    why: [
      {
        title: "Ăn món quen",
        description: "Kho thực đơn đa dạng vùng miền trên khắp cả nước cho bạn lựa chọn.",
        cta: "Xem kho thực phẩm",
      },
      {
        title: "Vừa sức người mới",
        description: "Cung cấp các bài tập tiên lợi đa dạng độ khó và ở mọi địa điểm giúp bạn linh hoạt tập luyện.",
        cta: "Xem kho bài tập",
      },
      {
        title: "Hiểu vì sao",
        description: "Cung cấp kho kiến thức miễn phí để bạn có thể tự bắt đầu từ con số 0.",
        cta: "Xem kho kiến thức",
      },
    ],
    closing_title: "Chọn dụng cụ và bắt đầu với",
    closing_cta: "Xem dụng cụ và nhận lịch tập",
  },
  about: {
    sections: [
      {
        title: "Điều TAPTOT thấy",
        body: "Việt Nam hiện nay thuộc top 10 quốc gia có tỷ lệ người dân ít vận động nhất thế giới, trong đó gần 9/10 thanh thiếu niên chưa đạt mức vận động thể chất theo khuyến nghị của Tổ chức Y tế Thế giới (WHO).",
      },
      {
        title: "Điều TAPTOT tin",
        body: "TAPTOT chắc rằng đây không phải vì chúng ta lười, mà vì chưa biết bắt đầu từ đâu, như thế nào. Vận động chia thành rất nhiều mảng nhỏ. Tự tìm hiểu mà không có lộ trình và mục tiêu — không chỉ trong tập luyện — khiến chúng ta khó duy trì và nhanh nhàm chán.",
      },
      {
        title: "Cách TAPTOT làm",
        body: "Vì vậy TAPTOT quyết định xây dựng một nền tảng giúp mọi người bắt đầu một hành trình của riêng mình để rèn luyện sức khỏe, thay đổi lối sống một cách nhanh chóng, đơn giản hơn.",
      },
      { title: "TAPTOT gồm những ai", body: "" },
    ],
    people: [
      { role: "Lập trình viên", name: "Trần Tài", bio: "Kiến thức rải rác, khó tìm được nguồn phù hợp cho người mới." },
      { role: "Huấn luyện viên", name: "Nguyễn Văn A", bio: "Người mới dễ bỏ cuộc vì không biết nên bắt đầu như nào." },
    ],
  },
  contact: {
    kicker: "HLV đồng hành",
    name: "Nguyễn Văn A",
    role: "Kết hợp với TAPTOT",
    bio: "Với kinh nghiệm hơn 10 năm tập luyện thi đấu và huấn luyện cho hàng trăm học viên cải thiện hình thể và sức khỏe. Tôi mong muốn góp sức vào hành trình đạt được mục tiêu của bạn.",
  },
  shop: {
    guide_title: "Hướng dẫn tạo lịch tập 100 ngày khi sử dụng dụng cụ của",
    video_caption: "Cách tạo lịch khi nhận dụng cụ của",
    catalog_title: "Chọn dụng cụ phù hợp",
    steps: [
      { title: "Tham gia sự kiện nhận ưu đãi giảm giá", description: "Thực hiện plank để nhận ưu đãi", cta: "Thử sức" },
      { title: "Chọn dụng cụ", description: "Chọn món phù hợp với cách bạn muốn tập.", cta: "Chọn ngay" },
      { title: "Nhận mã tạo lịch tập", description: "Mỗi sản phẩm được giao kèm một mã TAPTOT.", cta: "Nhập / Quét mã" },
    ],
  },
  events: {
    cards: [
      {
        title: "Đã kết thúc",
        summary: "Sự kiện này không còn mở.",
        reward: "",
        visible: false,
      },
      {
        title: "Plank giảm giá",
        summary: "Giữ plank đủ 1 phút để nhận ưu đãi cố định khi mua dụng cụ.",
        reward: "Giảm 10%",
        visible: true,
      },
    ],
    pushup: {
      heading: "Quy tắc sự kiện:",
      prep: "Sự kiện này không còn mở.",
      idle: "Nếu TAPTOT nhận diện bạn không làm gì trong 10 giây thì thử thách sẽ tự động kết thúc.",
      start: "Để bắt đầu bạn hãy nhấp chuột vào nút 「Bật camera」 bên dưới.",
      camera_title: "Cách đặt camera:",
      camera: [
        "Đặt điện thoại hoặc máy tính ngang, tựa tường hoặc giá, cách người 2–3 mét.",
        "Máy nhìn nghiêng bên hông.",
        "Toàn thân từ đầu đến chân nằm trong khung. Bật đèn phòng.",
      ],
    },
    plank: {
      heading: "Quy tắc sự kiện:",
      prep: "Bạn có 15 giây để chuẩn bị và 1 phút để giữ plank.",
      form: "Không cần đúng form liên tục. Vỡ form không quá 5 giây thì đồng hồ 1 phút vẫn chạy. Giữ đủ 1 phút là hoàn thành. Vỡ form quá 5 giây thì thử thách thất bại.",
      start: "Để bắt đầu bạn hãy nhấp chuột vào nút 「Bật camera」 bên dưới.",
      camera_title: "Cách đặt camera:",
      camera: [
        "Đặt điện thoại hoặc máy tính ngang, tựa tường hoặc giá, cách người 2–3 mét.",
        "Máy nhìn nghiêng bên hông khi bạn giữ plank.",
        "Toàn thân từ đầu đến chân nằm trong khung. Bật đèn phòng.",
        "Khuỷu hoặc tay thẳng, thân từ đầu đến gót thẳng, hông không võng và không nhô.",
      ],
    },
  },
  challenge: {
    why_title: "Vì sao 100 ngày?",
    why_body:
      "Vì 100 ngày là thời gian đủ dài để bạn tạo dựng thói quen lành mạnh và cũng là khoảng thời gian đủ để bạn thấy cơ thể thay đổi thành một phiên bản tốt hơn.",
    phases_heading: "Thử thách gồm những gì",
    phases: [
      { weeks: "Tuần 1–4", title: "Làm quen & dựng nền", description: "Tập vừa sức, quen nhịp sống mới." },
      { weeks: "Tuần 5–8", title: "Tăng dần độ khó", description: "Tăng dần cường độ, bước vào giai đoạn thay đổi rõ rệt." },
      { weeks: "Tuần 9–14", title: "Củng cố thói quen", description: "Giữ nhịp dài hạn, kết thúc thử thách vững vàng." },
    ],
    benefits_heading: "Bạn nhận được gì",
    benefits: [
      {
        title: "Lịch tập phù hợp thời gian biểu",
        description:
          "Lịch tập cá nhân hóa với thời gian biểu của bạn, có video hướng dẫn tập và đi kèm giải thích dễ hiểu giúp bạn nhanh chóng làm quen.",
      },
      {
        title: "Lịch ăn phù hợp sở thích",
        description: "Ăn chế độ nhưng không hề gò bó, bạn có thể chọn món ăn mình muốn ăn nhưng vẫn đạt được mục tiêu thay đổi vóc dáng.",
      },
    ],
    who_heading: "Ai hợp với thử thách này?",
    who: [
      "Muốn thay đổi vóc dáng bản thân nhưng chưa biết bắt đầu từ đâu.",
      "Muốn dáng đẹp nhưng vẫn muốn ăn linh hoạt, chế độ ăn không quá khắt khe.",
      "Muốn có một lịch trình rõ ràng phù hợp với địa điểm, mục tiêu và thời gian biểu cá nhân.",
    ],
  },
  nav: {
    start: "Bắt đầu",
    about: "Về TAPTOT",
    shop: "Dụng cụ",
    explore: "Khám phá",
    explore_exercises: "Kho bài tập",
    explore_foods: "Kho thực phẩm",
    explore_knowledge: "Kho kiến thức",
    community: "Cộng đồng",
    community_trainer: "Huấn luyện viên",
    community_events: "Sự kiện",
    community_challenge: "Thử thách 100 ngày",
    community_calories: "Máy tính calo",
    community_feedback: "Góp ý",
    community_faq: "Câu hỏi thường gặp",
  },
  footer: {
    phone: "SĐT: +81 70 9133 5675",
    email: "Email: tai.tran@taptot.vn",
    facebook: "Facebook: Taptot.vn",
    tiktok: "TikTok: @taptot.vn",
  },
};

export type SitePageMedia = {
  home_challenge_youtube_id: string;
  shop_guide_youtube_id: string;
  service_lo_trinh_image_url: string;
  service_dung_cu_image_url: string;
  service_hlv_image_url: string;
  about_hero_image_url: string;
  about_founder_image_url: string;
  about_trainer_image_url: string;
  contact_trainer_image_url: string;
  success_stories: SuccessStory[];
  success_stories_visible: boolean;
  bo_cong_thuong_url: string;
  footer_phone_href: string;
  footer_email_href: string;
  footer_facebook_href: string;
  footer_tiktok_href: string;
  page_headers: Record<PageHeaderKey, PageHeader>;
  site_copy: SiteCopy;
};

const STORY_PHOTOS = ["/brand/taptot-bia-vuong.png", "/brand/taptot-logo-vuong.png"];

export function defaultSuccessStories(): SuccessStory[] {
  return SAMPLE_PEOPLE.map((person, index) => ({
    image_url: STORY_PHOTOS[index % STORY_PHOTOS.length],
    logo_url: DEFAULT_SUCCESS_LOGO,
    ...person,
  }));
}

export const SITE_PAGE_MEDIA_DEFAULTS: SitePageMedia = {
  home_challenge_youtube_id: DEFAULT_YOUTUBE_ID,
  shop_guide_youtube_id: DEFAULT_YOUTUBE_ID,
  service_lo_trinh_image_url: "/home-lo-trinh.png",
  service_dung_cu_image_url: "/home-dung-cu.jpg",
  service_hlv_image_url: "/home-hlv.png",
  about_hero_image_url: "/hero-gym.jpg",
  about_founder_image_url: "/tran-tai.jpg",
  about_trainer_image_url: "",
  contact_trainer_image_url: "/hlv-nguyen-van-tien.jpg",
  success_stories: defaultSuccessStories(),
  success_stories_visible: true,
  bo_cong_thuong_url: "",
  footer_phone_href: CONTACT_PHONE_HREF,
  footer_email_href: `mailto:${CONTACT_EMAIL}`,
  footer_facebook_href: CONTACT_FACEBOOK,
  footer_tiktok_href: CONTACT_TIKTOK,
  page_headers: PAGE_HEADER_DEFAULTS,
  site_copy: SITE_COPY_DEFAULTS,
};

export function youtubeEmbedSrc(id: string): string {
  return `https://www.youtube-nocookie.com/embed/${id}?mute=1`;
}

export function siteImageSrc(url: string | null | undefined): string {
  const raw = (url || "").trim();
  if (!raw) return "";
  if (raw.startsWith("/") && !raw.startsWith("/media/")) return raw;
  return mediaUrl(raw) || raw;
}

function storyFromPartial(raw: Partial<SuccessStory> | undefined, index: number): SuccessStory {
  const fallback = defaultSuccessStories()[index];
  return {
    image_url: storedMediaPath(raw?.image_url ?? fallback.image_url),
    logo_url: storedMediaPath(raw?.logo_url ?? fallback.logo_url),
    name: raw?.name ?? "",
    occupation: raw?.occupation ?? "",
    quote: raw?.quote ?? "",
  };
}

function withSampleCopy(stories: SuccessStory[]): SuccessStory[] {
  const hasCopy = stories.some((story) => story.name.trim() || story.occupation.trim() || story.quote.trim());
  if (hasCopy) return stories;
  return defaultSuccessStories().map((sample, index) => ({
    ...sample,
    image_url: stories[index]?.image_url || sample.image_url,
    logo_url: stories[index]?.logo_url || sample.logo_url,
  }));
}

function fillCopy<T>(fallback: T, raw: unknown): T {
  if (typeof fallback === "boolean") {
    return (typeof raw === "boolean" ? raw : fallback) as T;
  }
  if (typeof fallback === "string") {
    const text = typeof raw === "string" ? raw.trim() : "";
    return (text || fallback) as T;
  }
  if (Array.isArray(fallback)) {
    const src = Array.isArray(raw) ? raw : [];
    return fallback.map((item, index) => fillCopy(item, src[index])) as T;
  }
  if (fallback && typeof fallback === "object") {
    const src = raw && typeof raw === "object" ? (raw as Record<string, unknown>) : {};
    const out: Record<string, unknown> = {};
    for (const key of Object.keys(fallback)) {
      out[key] = fillCopy((fallback as Record<string, unknown>)[key], src[key]);
    }
    return out as T;
  }
  return fallback;
}

function mergePageHeaders(raw: Partial<Record<PageHeaderKey, Partial<PageHeader>>> | undefined): Record<PageHeaderKey, PageHeader> {
  const headers = {} as Record<PageHeaderKey, PageHeader>;
  for (const key of PAGE_HEADER_ORDER) {
    const item = raw?.[key];
    const fallback = PAGE_HEADER_DEFAULTS[key];
    headers[key] = {
      title: (item?.title || "").trim() || fallback.title,
      subtitle: (item?.subtitle || "").trim() || fallback.subtitle,
      image_url: storedMediaPath(item?.image_url ?? fallback.image_url),
    };
  }
  return headers;
}

function withStoredImagePaths(media: SitePageMedia): SitePageMedia {
  const incoming = Array.isArray(media.success_stories) ? media.success_stories : [];
  return {
    ...media,
    service_lo_trinh_image_url: storedMediaPath(media.service_lo_trinh_image_url),
    service_dung_cu_image_url: storedMediaPath(media.service_dung_cu_image_url),
    service_hlv_image_url: storedMediaPath(media.service_hlv_image_url),
    about_hero_image_url: storedMediaPath(media.about_hero_image_url),
    about_founder_image_url: storedMediaPath(media.about_founder_image_url),
    about_trainer_image_url: storedMediaPath(media.about_trainer_image_url),
    contact_trainer_image_url: storedMediaPath(media.contact_trainer_image_url),
    page_headers: mergePageHeaders(media.page_headers),
    site_copy: fillCopy(SITE_COPY_DEFAULTS, media.site_copy),
    success_stories: withSampleCopy(
      Array.from({ length: SUCCESS_STORY_COUNT }, (_, index) => storyFromPartial(incoming[index], index)),
    ),
    success_stories_visible: media.success_stories_visible !== false,
  };
}

export async function fetchSitePageMedia(): Promise<SitePageMedia> {
  try {
    const data = await apiFetch<Partial<SitePageMedia>>("/site/page-media");
    return withStoredImagePaths({ ...SITE_PAGE_MEDIA_DEFAULTS, ...data });
  } catch {
    return SITE_PAGE_MEDIA_DEFAULTS;
  }
}

export function patchSitePageMedia(
  body: Partial<Omit<SitePageMedia, "success_stories">> & {
    success_stories?: SuccessStory[];
    page_headers?: Partial<Record<PageHeaderKey, Partial<PageHeader>>>;
    home_challenge_youtube?: string;
    shop_guide_youtube?: string;
  },
) {
  const payload: Record<string, unknown> = { ...body };
  for (const [key, value] of Object.entries(payload)) {
    if (typeof value === "string" && key.endsWith("_image_url")) payload[key] = storedMediaPath(value);
  }
  if (body.page_headers) {
    payload.page_headers = Object.fromEntries(
      Object.entries(body.page_headers).map(([key, header]) => [
        key,
        header
          ? { ...header, image_url: header.image_url == null ? header.image_url : storedMediaPath(header.image_url) }
          : header,
      ]),
    );
  }
  if (body.success_stories) {
    payload.success_stories = body.success_stories.map((story) => ({
      ...story,
      image_url: storedMediaPath(story.image_url),
      logo_url: storedMediaPath(story.logo_url),
    }));
  }
  return apiFetch<SitePageMedia>("/admin/site/page-media", { method: "PATCH", body: JSON.stringify(payload) }, {
    auth: true,
  });
}
