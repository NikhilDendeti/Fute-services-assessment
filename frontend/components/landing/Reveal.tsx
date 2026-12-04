"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";

/** Fades content up once when it scrolls into view. Hidden only when scripting is enabled (see globals.css). */
export function Reveal({ children, className = "", delay = 0 }: { children: ReactNode; className?: string; delay?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  const [shown, setShown] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setShown(true);
          io.disconnect();
        }
      },
      { threshold: 0.12 },
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  return (
    <div ref={ref} style={delay ? { transitionDelay: `${delay}ms` } : undefined} className={`reveal ${shown ? "is-in" : ""} ${className}`}>
      {children}
    </div>
  );
}
