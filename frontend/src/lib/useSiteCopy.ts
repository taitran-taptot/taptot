"use client";

import { useEffect, useState } from "react";
import { SITE_COPY_DEFAULTS, fetchSitePageMedia, type SiteCopy } from "./sitePageMedia";

let cachedCopy: SiteCopy | null = null;
let copyRequest: Promise<SiteCopy> | null = null;

function loadSiteCopy(): Promise<SiteCopy> {
  if (!copyRequest) {
    copyRequest = fetchSitePageMedia()
      .then((media) => {
        cachedCopy = media.site_copy;
        return media.site_copy;
      })
      .finally(() => {
        copyRequest = null;
      });
  }
  return copyRequest;
}

export function useSiteCopy(): SiteCopy {
  const [copy, setCopy] = useState<SiteCopy>(cachedCopy ?? SITE_COPY_DEFAULTS);

  useEffect(() => {
    let live = true;
    void loadSiteCopy().then((next) => {
      if (live) setCopy(next);
    });
    return () => {
      live = false;
    };
  }, []);

  return copy;
}

/** Event cards stay hidden until the public site copy arrives, so an admin-off event does not flash. */
export function useEventCards(): SiteCopy["events"]["cards"] | null {
  const [cards, setCards] = useState<SiteCopy["events"]["cards"] | null>(null);

  useEffect(() => {
    let live = true;
    void loadSiteCopy().then((next) => {
      if (live) setCards(next.events.cards);
    });
    return () => {
      live = false;
    };
  }, []);

  return cards;
}

/** null while the public copy is still loading. */
export function useEventListed(index: number): boolean | null {
  const [listed, setListed] = useState<boolean | null>(null);

  useEffect(() => {
    let live = true;
    void fetchSitePageMedia()
      .then((media) => {
        if (!live) return;
        const card = media.site_copy.events.cards[index];
        setListed(card?.visible !== false);
      })
      .catch(() => {
        if (live) setListed(true);
      });
    return () => {
      live = false;
    };
  }, [index]);

  return listed;
}
