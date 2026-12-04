"use client";

import Link from "next/link";
import { useAuth } from "@/lib/auth";
import { buttonClass } from "@/lib/buttonClass";

/** Primary call to action: "Sign in" for visitors, "Open dashboard" when already signed in. */
export function CtaLink({ variant = "primary", className = "" }: { variant?: "primary" | "light"; className?: string }) {
  const { me } = useAuth();
  const signedIn = !!me?.current;
  return (
    <Link href={signedIn ? "/dashboard" : "/login"} className={buttonClass(variant, `px-5 py-3 ${className}`)}>
      {signedIn ? "Open dashboard" : "Sign in"} <span aria-hidden>→</span>
    </Link>
  );
}
