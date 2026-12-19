"use client";

import React, { useEffect, useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { QRCodeSVG } from "qrcode.react";
import { Play, Pause, Square, Download, RefreshCw, AlertTriangle, CheckCircle2 } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { StatCard } from "@/components/stat-card";
import { apiFetch, downloadReport } from "@/lib/api";

interface Offering { id: string; subject_code: string; subject_name: string; section_name: string; }
interface SessionItem { id: string; subject_code: string; subject_name: string; classroom: string | null; status: string; opening_time: string; closing_time: string; }
interface RecordItem { id: string; student_id: string; roll_number: string; student_name: string; status: string; verification_method: string; risk_score: number; marked_at: string; remarks: string | null; }

export default function FacultyPage() {
  const qc = useQueryClient();
  const [selectedSessionId, setSelectedSessionId] = useState<string | null>(null);
  const [selectedOfferingId, setSelectedOfferingId] = useState<string>("");
  const [overrideTarget, setOverrideTarget] = useState<RecordItem | null>(null);
  const [overrideStatus, setOverrideStatus] = useState<"present" | "late" | "absent" | "excused">("present");
  const [overrideReason, setOverrideReason] = useState("");
  const [notice, setNotice] = useState<string | null>(null);

  const offerings = useQuery({
    queryKey: ["offerings"],
    queryFn: () => apiFetch<{ items: Offering[] }>("/admin/course-offerings"),
  });

  const activeSessions = useQuery({
    queryKey: ["active-sessions"],
    queryFn: () => apiFetch<{ items: SessionItem[] }>("/attendance/sessions/active"),
    refetchInterval: 10_000,
  });

  const facultyStats = useQuery({
    queryKey: ["faculty-analytics"],
    queryFn: () => apiFetch<{ total_sessions: number; active_sessions: number; closed_sessions: number; attendance: { percentage: number } }>("/analytics/faculty"),
  });

  useEffect(() => {
    if (!selectedSessionId && activeSessions.data?.items.length) {
      setSelectedSessionId(activeSessions.data.items[0].id);
    }
  }, [activeSessions.data, selectedSessionId]);

  const qrQuery = useQuery({
    queryKey: ["session-qr", selectedSessionId],
    queryFn: () => apiFetch<{ qr_token: string; interval_seconds: number; expires_at: string }>(`/attendance/sessions/${selectedSessionId}/qr`),
    enabled: Boolean(selectedSessionId),
    refetchInterval: 15_000,
  });

  const corrections = useQuery({
    queryKey: ["pending-corrections"],
    queryFn: () => apiFetch<{ items: { id: string; student_name: string; roll_number: string; requested_status: string; reason: string; status: string }[] }>("/admin/corrections"),
  });

  const reviewCorrection = useMutation({
    mutationFn: ({ id, decision }: { id: string; decision: "approved" | "rejected" }) =>
      apiFetch(`/attendance/corrections/${id}/review`, {
        method: "POST",
        body: JSON.stringify({ decision, review_notes: `Reviewed by faculty (${decision})` }),
      }),
    onSuccess: () => {
      setNotice("Correction request updated.");
      qc.invalidateQueries({ queryKey: ["pending-corrections"] });
      qc.invalidateQueries({ queryKey: ["session-records", selectedSessionId] });
    },
  });

  const recordsQuery = useQuery({
    queryKey: ["session-records", selectedSessionId],
    queryFn: () => apiFetch<{ counts: Record<string, number>; items: RecordItem[] }>(`/attendance/sessions/${selectedSessionId}/records`),
    enabled: Boolean(selectedSessionId),
    refetchInterval: 6_000,
  });

  const createSession = useMutation({
    mutationFn: (offeringId: string) =>
      apiFetch<{ id: string }>("/attendance/sessions", {
        method: "POST",
        body: JSON.stringify({ course_offering_id: offeringId, start_immediately: true }),
      }),
    onSuccess: (data) => {
      setSelectedSessionId(data.id);
      setNotice("Attendance session opened with rotating QR challenge.");
      qc.invalidateQueries({ queryKey: ["active-sessions"] });
      qc.invalidateQueries({ queryKey: ["faculty-analytics"] });
    },
  });

  const transition = useMutation({
    mutationFn: ({ id, action }: { id: string; action: "start" | "pause" | "close" }) =>
      apiFetch(`/attendance/sessions/${id}/${action}`, { method: "POST" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["active-sessions"] });
      qc.invalidateQueries({ queryKey: ["faculty-analytics"] });
    },
  });

  const manualOverride = useMutation({
    mutationFn: () =>
      apiFetch("/attendance/manual-override", {
        method: "POST",
        body: JSON.stringify({
          attendance_session_id: selectedSessionId,
          student_id: overrideTarget?.student_id,
          new_status: overrideStatus,
          reason: overrideReason,
        }),
      }),
    onSuccess: () => {
      setOverrideTarget(null);
      setOverrideReason("");
      setNotice("Manual override saved with immutable audit trail.");
      qc.invalidateQueries({ queryKey: ["session-records", selectedSessionId] });
    },
  });

  const counts = recordsQuery.data?.counts ?? { present: 0, late: 0, absent: 0, pending_review: 0, rejected: 0 };

  return (
    <AppShell title="Faculty Live Control" subtitle="Manage assigned lectures, rotating classroom QR challenges, and audited overrides">
      {notice && (
        <div className="mb-4 flex items-center gap-2 rounded-lg bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-900 px-4 py-2.5 text-sm text-emerald-700 dark:text-emerald-300">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        <StatCard label="Active Sessions" value={facultyStats.data?.active_sessions ?? 0} tone="success" />
        <StatCard label="Present (Selected)" value={counts.present ?? 0} />
        <StatCard label="Pending Review" value={counts.pending_review ?? 0} tone={(counts.pending_review ?? 0) > 0 ? "warning" : "default"} />
        <StatCard label="Avg Attendance" value={`${facultyStats.data?.attendance.percentage ?? 0}%`} />
      </div>

      <div className="grid lg:grid-cols-3 gap-6">
        {/* Left column: Create session + Rotating QR */}
        <div className="space-y-6">
          <div className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-5">
            <h2 className="text-sm font-semibold mb-3">Start Attendance Session</h2>
            <select
              value={selectedOfferingId}
              onChange={(e) => setSelectedOfferingId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-950 px-3 py-2 text-sm mb-3"
              aria-label="Select course offering"
            >
              <option value="">Select assigned subject & section</option>
              {offerings.data?.items.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.subject_code} — {o.subject_name} (Sec {o.section_name})
                </option>
              ))}
            </select>
            <button
              type="button"
              disabled={!selectedOfferingId || createSession.isPending}
              onClick={() => createSession.mutate(selectedOfferingId)}
              className="w-full flex items-center justify-center gap-2 rounded-lg bg-brand hover:bg-brand-hover text-white py-2 text-sm font-medium disabled:opacity-50"
            >
              <Play className="w-4 h-4" />
              Open Live Session
            </button>
          </div>

          <div className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-5">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-sm font-semibold">Rotating Classroom QR</h2>
              <button
                type="button"
                onClick={() => qrQuery.refetch()}
                className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-navy-800"
                aria-label="Refresh QR token"
              >
                <RefreshCw className="w-4 h-4 text-slate-500" />
              </button>
            </div>
            {qrQuery.data ? (
              <div className="flex flex-col items-center">
                <div className="p-4 bg-white rounded-xl border border-slate-200">
                  <QRCodeSVG value={qrQuery.data.qr_token} size={184} level="M" />
                </div>
                <p className="mt-3 text-xs text-slate-500 text-center">
                  HMAC-signed · Rotates every {qrQuery.data.interval_seconds}s
                </p>
                <p className="mt-1 text-[11px] font-mono text-slate-400">
                  Expires: {new Date(qrQuery.data.expires_at).toLocaleTimeString()}
                </p>
              </div>
            ) : (
              <p className="text-sm text-slate-500 py-8 text-center">Select or start an active session to project its QR challenge.</p>
            )}
          </div>
        </div>

        {/* Right 2 columns: Active sessions + live records */}
        <div className="lg:col-span-2 space-y-6">
          <div className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-5">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
              <h2 className="text-sm font-semibold">Active Sessions</h2>
              <div className="flex gap-2">
                {(["csv", "xlsx", "pdf"] as const).map((fmt) => (
                  <button
                    key={fmt}
                    type="button"
                    onClick={() => downloadReport("attendance_summary", fmt)}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 dark:border-navy-700 text-xs font-medium hover:bg-slate-50 dark:hover:bg-navy-800"
                  >
                    <Download className="w-3.5 h-3.5" />
                    {fmt.toUpperCase()}
                  </button>
                ))}
              </div>
            </div>
            <div className="space-y-2">
              {activeSessions.data?.items.length ? (
                activeSessions.data.items.map((s) => (
                  <div
                    key={s.id}
                    onClick={() => setSelectedSessionId(s.id)}
                    className={`flex flex-wrap items-center justify-between gap-3 p-3.5 rounded-lg border cursor-pointer transition-colors ${
                      selectedSessionId === s.id
                        ? "border-brand bg-indigo-50/50 dark:bg-indigo-950/30"
                        : "border-slate-200 dark:border-navy-800 hover:bg-slate-50 dark:hover:bg-navy-800/40"
                    }`}
                  >
                    <div>
                      <div className="text-sm font-medium">{s.subject_code} — {s.subject_name}</div>
                      <div className="text-xs text-slate-500">Room: {s.classroom ?? "TBA"} · Status: {s.status}</div>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={(e) => { e.stopPropagation(); transition.mutate({ id: s.id, action: "pause" }); }}
                        className="p-1.5 rounded-lg border border-amber-300 text-amber-700 hover:bg-amber-50"
                        aria-label="Pause session"
                      >
                        <Pause className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={(e) => { e.stopPropagation(); transition.mutate({ id: s.id, action: "close" }); }}
                        className="p-1.5 rounded-lg border border-red-300 text-red-700 hover:bg-red-50"
                        aria-label="Close session"
                      >
                        <Square className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                ))
              ) : (
                <p className="text-sm text-slate-500 py-4">No active sessions right now.</p>
              )}
            </div>
          </div>

          <div className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-200 dark:border-navy-800 flex items-center justify-between">
              <h2 className="text-sm font-semibold">Live Attendance Records</h2>
              <span className="text-xs text-slate-500">{recordsQuery.data?.items.length ?? 0} students recorded</span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="bg-slate-50 dark:bg-navy-950 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-3 text-left">Roll No</th>
                    <th className="px-4 py-3 text-left">Student</th>
                    <th className="px-4 py-3 text-left">Status</th>
                    <th className="px-4 py-3 text-left">Risk</th>
                    <th className="px-4 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
                  {recordsQuery.data?.items.map((rec) => (
                    <tr key={rec.id}>
                      <td className="px-4 py-3 font-mono text-xs">{rec.roll_number}</td>
                      <td className="px-4 py-3 font-medium">{rec.student_name}</td>
                      <td className="px-4 py-3">
                        <span className={`inline-flex px-2 py-0.5 rounded-full text-xs font-medium ${
                          rec.status === "present" ? "bg-emerald-50 text-emerald-700"
                          : rec.status === "late" ? "bg-amber-50 text-amber-700"
                          : rec.status === "pending_review" ? "bg-indigo-50 text-indigo-700"
                          : "bg-red-50 text-red-700"
                        }`}>
                          {rec.status}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-xs">{rec.risk_score.toFixed(2)}</td>
                      <td className="px-4 py-3 text-right">
                        <button
                          type="button"
                          onClick={() => { setOverrideTarget(rec); setOverrideStatus("present"); }}
                          className="text-xs font-medium text-brand hover:underline"
                        >
                          Override
                        </button>
                      </td>
                    </tr>
                  ))}
                  {!recordsQuery.data?.items.length && (
                    <tr><td colSpan={5} className="px-4 py-8 text-center text-slate-500">No attendance records submitted yet for this session.</td></tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
          <div className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-200 dark:border-navy-800">
              <h2 className="text-sm font-semibold">Pending Correction Requests</h2>
            </div>
            <div className="divide-y divide-slate-100 dark:divide-navy-800">
              {corrections.data?.items.filter((c) => c.status === "pending").map((c) => (
                <div key={c.id} className="p-4 flex flex-wrap items-center justify-between gap-3 text-xs">
                  <div>
                    <div className="font-medium text-sm">{c.student_name} <span className="font-mono text-xs text-slate-500">({c.roll_number})</span></div>
                    <div className="text-slate-500 mt-0.5">Requested: <strong>{c.requested_status}</strong> — {c.reason}</div>
                  </div>
                  <div className="flex gap-2">
                    <button type="button" onClick={() => reviewCorrection.mutate({ id: c.id, decision: "approved" })} className="px-3 py-1.5 rounded-lg bg-emerald-600 text-white font-medium">Approve</button>
                    <button type="button" onClick={() => reviewCorrection.mutate({ id: c.id, decision: "rejected" })} className="px-3 py-1.5 rounded-lg border border-red-300 text-red-700 font-medium">Reject</button>
                  </div>
                </div>
              ))}
              {!corrections.data?.items.some((c) => c.status === "pending") && (
                <div className="p-6 text-center text-xs text-slate-500">No pending correction requests.</div>
              )}
            </div>
          </div>
        </div>
      </div>

      {overrideTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4" role="dialog" aria-modal="true">
          <div className="w-full max-w-md rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-6 space-y-4">
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-5 h-5 text-amber-500" />
              <h3 className="font-semibold">Audited Manual Override</h3>
            </div>
            <p className="text-sm text-slate-600 dark:text-slate-300">
              Updating <strong>{overrideTarget.student_name}</strong> ({overrideTarget.roll_number}). A mandatory reason is permanently recorded in the audit trail.
            </p>
            <select
              value={overrideStatus}
              onChange={(e) => setOverrideStatus(e.target.value as typeof overrideStatus)}
              className="w-full rounded-lg border border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-950 px-3 py-2 text-sm"
            >
              <option value="present">Present</option>
              <option value="late">Late</option>
              <option value="absent">Absent</option>
              <option value="excused">Excused</option>
            </select>
            <textarea
              required
              minLength={5}
              rows={3}
              value={overrideReason}
              onChange={(e) => setOverrideReason(e.target.value)}
              placeholder="Mandatory reason (min 5 characters)..."
              className="w-full rounded-lg border border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-950 px-3 py-2 text-sm"
            />
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setOverrideTarget(null)} className="px-4 py-2 rounded-lg border text-sm">Cancel</button>
              <button
                type="button"
                disabled={overrideReason.trim().length < 5 || manualOverride.isPending}
                onClick={() => manualOverride.mutate()}
                className="px-4 py-2 rounded-lg bg-brand text-white text-sm font-medium disabled:opacity-50"
              >
                Save Audited Override
              </button>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
