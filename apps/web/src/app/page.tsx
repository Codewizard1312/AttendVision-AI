"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/components/providers";

export default function HomePage() {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (loading) return;
    if (!user) {
      router.replace("/login");
    } else if (user.roles.includes("college_admin") || user.roles.includes("hod") || user.roles.includes("super_admin")) {
      router.replace("/admin");
    } else if (user.roles.includes("faculty")) {
      router.replace("/faculty");
    } else {
      router.replace("/student");
    }
  }, [user, loading, router]);

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-navy-950">
      <div className="text-sm text-slate-500">Loading AttendVision AI...</div>
    </div>
  );
}
