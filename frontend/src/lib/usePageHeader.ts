"use client";

import { useEffect, useState } from "react";
import {
  PAGE_HEADER_DEFAULTS,
  fetchSitePageMedia,
  type PageHeader,
  type PageHeaderKey,
} from "@/lib/sitePageMedia";

export function usePageHeader(key: PageHeaderKey): PageHeader {
  const [header, setHeader] = useState<PageHeader>(PAGE_HEADER_DEFAULTS[key]);

  useEffect(() => {
    let live = true;
    void fetchSitePageMedia().then((media) => {
      if (live) setHeader(media.page_headers[key]);
    });
    return () => {
      live = false;
    };
  }, [key]);

  return header;
}
