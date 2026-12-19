"use client";

import React from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  ShieldCheck, LayoutDashboard, QrCode, Users, LogOut, Moon, Sun, GraduationCap, Settings2, Camera,
} from "lucide-react";
import { useAuth } from "./providers";

const NAV_ITEMS = [
  { href: "/faculty", label: "Faculty Live", icon: QrCode, roles: ["faculty", "college_admin", "hod", "super_admin"] },
  { href: "/admin", label: "Admin & HOD", icon: LayoutDashboard, roles: ["college_admin", "hod", "super_admin"] },
  { href: "/admin/manage", label: "Manage Campus", icon: Settings2, roles: ["college_admin", "super_admin"] },
  { href: "/student", label: "Student View", icon: GraduationCap, roles: ["student", "college_admin", "super_admin"] },
  { href: "/student/enroll", label: "Live Camera Test", icon: Camera, roles: ["student", "college_admin", "super_admin"] },
];

export function AppShell({ title, subtitle, children }: { title: string; subtitle: string; children: React.ReactNode }) {
  const { user, dark, toggleDark, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();

  const visibleNav = NAV_ITEMS.filter(
    (item) => !user || item.roles.some((r) => user.roles.includes(r))
  );

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-navy-950">
      <aside className="hidden md:flex md:w-64 flex-col bg-navy-900 text-slate-100 border-r border-navy-800">
        <div className="h-16 px-6 flex items-center gap-3 border-b border-navy-800">
          <div className="w-9 h-9 rounded-lg bg-brand flex items-center justify-center">
            <ShieldCheck className="w-5 h-5 text-white" aria-hidden="true" />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-tight">AttendVision AI</div>
            <div className="text-[11px] text-slate-400">Enterprise Campus</div>
          </div>
        </div>

        <nav className="flex-1 p-4 space-y-1" aria-label="Primary">
          {visibleNav.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                  active
                    ? "bg-brand text-white"
                    : "text-slate-300 hover:bg-navy-800 hover:text-white"
                }`}
              >
                <Icon className="w-4 h-4" aria-hidden="true" />
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="p-4 border-t border-navy-800 space-y-3">
          {user && (
            <div className="px-2">
              <div className="text-sm font-medium truncate">{user.full_name}</div>
              <div className="text-xs text-slate-400 truncate">{user.roles.join(", ")}</div>
            </div>
          )}
          <button
            type="button"
            onClick={() => { logout(); router.push("/login"); }}
            className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-sm text-slate-300 hover:bg-navy-800 hover:text-white transition-colors"
          >
            <LogOut className="w-4 h-4" aria-hidden="true" />
            Sign Out
          </button>
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 px-4 md:px-8 flex items-center justify-between bg-white dark:bg-navy-900 border-b border-slate-200 dark:border-navy-800">
          <div className="min-w-0">
            <h1 className="text-lg font-semibold text-slate-900 dark:text-white truncate">{title}</h1>
            <p className="text-xs text-slate-500 dark:text-slate-400 truncate">{subtitle}</p>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={toggleDark}
              aria-label={dark ? "Switch to light mode" : "Switch to dark mode"}
              className="p-2 rounded-lg border border-slate-200 dark:border-navy-700 hover:bg-slate-100 dark:hover:bg-navy-800 transition-colors"
            >
              {dark ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-slate-600" />}
            </button>
            <div className="hidden sm:flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300 text-xs font-medium">
              <Users className="w-3.5 h-3.5" aria-hidden="true" />
              Tenant Isolated
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 md:p-8 max-w-7xl w-full mx-auto">{children}</main>
      </div>
    </div>
  );
}
