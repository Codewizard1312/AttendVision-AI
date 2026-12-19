"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, ShieldCheck } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { StatCard } from "@/components/stat-card";
import { apiFetch } from "@/lib/api";

export default function StudentPage() {
  const analytics = useQuery({
    queryKey: ["student-analytics"],
    queryFn: () => apiFetch<{
      overall: { percentage: number; attended: number; conducted: number; is_shortage: boolean; classes_needed_for_target: number; classes_can_miss: number };
      subjects: { subject_code: string; subject_name: string; percentage: number; attended: number; conducted: number; is_shortage: boolean; classes_needed_for_target: number }[];
    }>("/students/me/analytics"),
  });

  const bio = useQuery({
    queryKey: ["bio-status"],
    queryFn: () => apiFetch<{ enrolled: boolean; consent_given: boolean; non_biometric_approved: boolean }>("/biometrics/enrollment/status"),
  });

  const overall = analytics.data?.overall;

  return (
    <AppShell title="Student Attendance Overview" subtitle="Live facial check-in is performed through the AttendVision AI mobile app">
      {overall?.is_shortage && (
        <div className="mb-5 flex items-start gap-3 rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-900 p-4 text-sm text-amber-800 dark:text-amber-200">
          <AlertTriangle className="w-5 h-5 shrink-0 mt-0.5" />
          <div>
            <strong>Attendance Shortage Warning:</strong> Attend the next {overall.classes_needed_for_target} lecture(s) to reach the 75% institutional requirement.
          </div>
        </div>
      )}

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        <StatCard label="Overall Attendance" value={`${overall?.percentage ?? 0}%`} tone={overall?.is_shortage ? "warning" : "success"} />
        <StatCard label="Classes Attended" value={`${overall?.attended ?? 0} / ${overall?.conducted ?? 0}`} />
        <StatCard label="Safe to Miss" value={overall?.classes_can_miss ?? 0} />
        <StatCard label="Needed for 75%" value={overall?.classes_needed_for_target ?? 0} tone={(overall?.classes_needed_for_target ?? 0) > 0 ? "danger" : "default"} />
      </div>

      <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4 mb-6">
        {analytics.data?.subjects.map((sub) => (
          <div key={sub.subject_code} className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-mono text-slate-500">{sub.subject_code}</span>
              <span className={`text-sm font-bold ${sub.is_shortage ? "text-amber-600" : "text-emerald-600"}`}>{sub.percentage}%</span>
            </div>
            <h3 className="text-sm font-semibold mt-1">{sub.subject_name}</h3>
            <div className="mt-3 h-2 rounded-full bg-slate-100 dark:bg-navy-800 overflow-hidden">
              <div
                className={`h-full rounded-full ${sub.is_shortage ? "bg-amber-500" : "bg-emerald-500"}`}
                style={{ width: `${Math.min(100, sub.percentage)}%` }}
              />
            </div>
            <p className="mt-2 text-xs text-slate-500">{sub.attended} / {sub.conducted} attended</p>
          </div>
        ))}
      </div>

      <div className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-5 flex items-center gap-3">
        <ShieldCheck className="w-5 h-5 text-brand shrink-0" />
        <div className="text-sm">
          <strong>Biometric & Privacy Status:</strong>{" "}
          {bio.data?.enrolled ? "Enrolled (encrypted template)" : "Not enrolled"} ·{" "}
          {bio.data?.non_biometric_approved ? "Non-biometric alternative approved" : "Standard policy"}
        </div>
      </div>
    </AppShell>
  );
}
