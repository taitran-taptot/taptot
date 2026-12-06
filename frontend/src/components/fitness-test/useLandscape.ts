"use client";

import { useEffect, useState } from "react";

/** True while the viewport is wider than it is tall. Portrait stays the default. */
export function useLandscape(): boolean {
  const [landscape, setLandscape] = useState(false);

  useEffect(() => {
    const query = window.matchMedia("(orientation: landscape)");
    const apply = () => setLandscape(query.matches);
    apply();
    query.addEventListener("change", apply);
    return () => query.removeEventListener("change", apply);
  }, []);

  return landscape;
}
