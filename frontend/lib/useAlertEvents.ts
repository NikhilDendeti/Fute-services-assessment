"use client";

import { useEffect } from "react";

/** Runs `callback` whenever the header bell detects a NEW alert, so a page can refresh its own data live. */
export function useOnNewAlerts(callback: () => void) {
  useEffect(() => {
    window.addEventListener("alerts:new", callback);
    return () => window.removeEventListener("alerts:new", callback);
  }, [callback]);
}
