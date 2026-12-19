"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, ShieldCheck, CalendarDays } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { StatCard } from "@/components/stat-card";
import { apiFetch } from "@/lib/api";

export default function StudentPage() {
  const qc = useQueryClient();
  const [leaveDate, setLeaveDate] = useState(new Date().toISOString().split("T")[0]);
  const [leaveType, setLeaveType] = useState<"medical" | "academic" | "personal" | "emergency">("medical");
  const [leaveReason, setLeaveReason] = useState("");
  const [msg, setMsg] = useState<string | null>(null);

  const analytics = useQuery({
    queryKey: ["student-analytics"],
    queryFn: () => apiFetch<{
      overall: { percentage: number; attended: number; conducted: number; is_shortage: boolean; classes_needed_for_target: number; classes_can_miss: number };
      subjects: { subject_code: string; subject_name: string; percentage: number; attended: number; conducted: number; is_shortage: boolean; classes_needed_for_target: number }[];
    }>("/students/me/analytics"),
  });

  const timetable = useQuery({
    queryKey: ["student-timetable"],
    queryFn: () => apiFetch<{ items: { id: string; day_name: string; start_time: string; end_time: string; subject_code: string; subject_name: string; classroom: string | null }[] }>("/students/me/timetable"),
  });

  const leaves = useQuery({
    queryKey: ["student-leaves"],
    queryFn: () => apiFetch<{ items: { id: string; start_date: string; end_date: string; leave_type: string; reason: string; status: string }[] }>("/students/me/leave-requests"),
  });

  const bio = useQuery({
    queryKey: ["bio-status"],
    queryFn: () => apiFetch<{ enrolled: boolean; consent_given: boolean; non_biometric_approved: boolean }>("/biometrics/enrollment/status"),
  });

  const submitLeave = useMutation({
    mutationFn: () => apiFetch("/students/me/leave-requests", {
      method: "POST",
      body: JSON.stringify({ start_date: leaveDate, end_date: leaveDate, leave_type: leaveType, reason: leaveReason }),
    }),
    onSuccess: () => {
      setLeaveReason("");
      setMsg("Leave request submitted.");
      qc.invalidateQueries({ queryKey: ["student-leaves"] });
    },
  });

  const overall = analytics.data?.overall;

  return (
    <AppShell title="Student Attendance Overview" subtitle="Subject attendance, shortage calculator, timetable, leave requests, and privacy status">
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
              <div className={`h-full rounded-full ${sub.is_shortage ? "bg-amber-500" : "bg-emerald-500"}`} style={{ width: `${Math.min(100, sub.percentage)}%` }} />
            </div>
            <p className="mt-2 text-xs text-slate-500">{sub.attended} / {sub.conducted} attended</p>
          </div>
        ))}
      </div>

      <div className="grid lg:grid-cols-2 gap-6 mb-6">
        <div className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-5">
          <div className="flex items-center gap-2 mb-3">
            <CalendarDays className="w-4 h-4 text-brand" />
            <h2 className="text-sm font-semibold">Weekly Timetable</h2>
          </div>
          <div className="space-y-2 max-h-64 overflow-y-auto">
            {timetable.data?.items.map((t) => (
              <div key={t.id} className="flex items-center justify-between text-xs p-2.5 rounded-lg bg-slate-50 dark:bg-navy-950">
                <div><strong>{t.day_name}</strong> · {t.subject_code} ({t.subject_name})</div>
                <span className="text-slate-500">{t.start_time}–{t.end_time} · {t.classroom ?? "TBA"}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-5 space-y-3">
          <h2 className="text-sm font-semibold">Submit Leave Request</h2>
          {msg && <div className="text-xs text-emerald-700">{msg}</div>}
          <div className="grid grid-cols-2 gap-2">
            <input type="date" value={leaveDate} onChange={(e) => setLeaveDate(e.target.value)} className="rounded-lg border border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-950 px-3 py-2 text-xs" />
            <select value={leaveType} onChange={(e) => setLeaveType(e.target.value as typeof leaveType)} className="rounded-lg border border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-950 px-3 py-2 text-xs">
              <option value="medical">Medical</option>
              <option value="academic">Academic</option>
              <option value="personal">Personal</option>
              <option value="emergency">Emergency</option>
            </select>
          </div>
          <input placeholder="Reason (min 5 chars)" value={leaveReason} onChange={(e) => setLeaveReason(e.target.value)} className="w-full rounded-lg border border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-950 px-3 py-2 text-xs" />
          <button type="button" disabled={leaveReason.trim().length < 5 || submitLeave.isPending} onClick={() => submitLeave.mutate()} className="rounded-lg bg-brand text-white px-4 py-2 text-xs font-medium disabled:opacity-50">
            Submit Leave Request
          </button>
          <div className="pt-2 space-y-1.5">
            {leaves.data?.items.map((l) => (
              <div key={l.id} className="text-xs flex justify-between p-2 rounded bg-slate-50 dark:bg-navy-950">
                <span>{l.start_date} · {l.leave_type}</span>
                <span className="font-medium capitalize">{l.status}</span>
              </div>
            ))}
          </div>
        </div>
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
