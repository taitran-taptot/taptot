"use client";

import { useState } from "react";
import CatalogLegalAdmin from "./CatalogLegalAdmin";
import CatalogSitePageMediaAdmin, { type SiteMediaPane } from "./CatalogSitePageMediaAdmin";

const PANES: Array<{ id: SiteMediaPane | "legal"; label: string }> = [
  { id: "headers", label: "Header" },
  { id: "videos", label: "Video" },
  { id: "home", label: "Ảnh trang chủ" },
  { id: "about", label: "Về TAPTOT" },
  { id: "contact", label: "Liên hệ" },
  { id: "shop", label: "Dụng cụ" },
  { id: "events", label: "Sự kiện" },
  { id: "challenge", label: "Thử thách" },
  { id: "stories", label: "Trải nghiệm" },
  { id: "footer", label: "Footer" },
  { id: "nav", label: "Menu" },
  { id: "legal", label: "Chính sách" },
];

export default function CatalogSiteContentAdmin() {
  const [pane, setPane] = useState<SiteMediaPane | "legal">("headers");

  return (
    <div>
      <h1 className="text-2xl font-bold tracking-tight">Nội dung web</h1>
      <div className="mt-4 flex flex-wrap gap-2">
        {PANES.map((item) => (
          <button
            key={item.id}
            type="button"
            className={
              pane === item.id
                ? "rounded-full bg-slate-900 px-4 py-2 text-sm font-semibold text-white"
                : "rounded-full bg-white px-4 py-2 text-sm font-semibold text-slate-600 ring-1 ring-slate-200"
            }
            onClick={() => setPane(item.id)}
          >
            {item.label}
          </button>
        ))}
      </div>
      <div className="mt-6">
        {pane === "legal" ? <CatalogLegalAdmin /> : <CatalogSitePageMediaAdmin embedded section={pane} />}
      </div>
    </div>
  );
}
