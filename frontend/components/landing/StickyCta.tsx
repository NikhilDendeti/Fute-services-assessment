"use client";

import { useEffect, useState } from "react";
import { CtaLink } from "./CtaLink";

/** Mobile-only bar that appears once the hero has scrolled away. */
export function StickyCta() {
  const [show, setShow] = useState(false);
  useEffect(() => {
    const onScroll = () => setShow(window.scrollY > 600);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);
  return (
    <div
      className={`fixed inset-x-0 bottom-0 z-30 border-t border-sand bg-paper/95 p-3 backdrop-blur transition md:hidden ${
        show ? "translate-y-0" : "translate-y-full"
      }`}
      aria-hidden={!show}
    >
      <CtaLink className="w-full" />
    </div>
  );
}
