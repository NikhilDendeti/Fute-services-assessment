"use client";

import { useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";
import { Shell } from "@/components/Shell";
import { Loading } from "@/components/ui";
import { useAuth } from "@/lib/auth";

/** Guards every signed-in page. This is only UX: the server enforces all permissions. */
export default function AppLayout({ children }: { children: ReactNode }) {
  const { me, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!loading && !me?.current) router.replace("/login");
  }, [loading, me, router]);

  if (loading || !me?.current) return <Loading />;
  return <Shell>{children}</Shell>;
}
