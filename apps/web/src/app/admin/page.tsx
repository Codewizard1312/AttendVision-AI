"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from "recharts";
import { Download, ShieldAlert, MapPin } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { StatCard } from "@/components/stat-card";
import { apiFetch, downloadReport } from "@/lib/api";

export default function AdminPage() {
  const inst = useQuery({
    queryKey: ["inst-analytics"],
    queryFn: () => apiFetch<{
      total_students: number;
      total_faculty: number;
      total_departments: number;
      active_sessions: number;
      open_security_events: number;
      overall_attendance: { percentage: number; conducted: number };
    }>("/analytics/institution"),
  });

  const depts = useQuery({
    queryKey: ["dept-analytics"],
    queryFn: () => apiFetch<{
      departments: { department_id: string; code: string; name: string; student_count: number; attendance_percentage: number }[];
    }>("/analytics/department"),
  });

  const security = useQuery({
    queryKey: ["security-events"],
    queryFn: () => apiFetch<{ items: { id: string; event_type: string; severity: string; description: string; created_at: string }[] }>("/admin/security-events"),
  });

  const campuses = useQuery({
    queryKey: ["campuses"],
    queryFn: () => apiFetch<{ items: { id: string; name: string; code: string; geofences: { id: string; name: string; geofence_type: string; radius_meters: number | null }[] }[] }>("/location/campuses"),
  });

  return (
    <AppShell title="Institution Administration & HOD" subtitle="Multi-tenant campus overview, department comparisons, geofences, and security events">
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4 mb-6">
        <StatCard label="Students" value={inst.data?.total_students ?? 0} />
        <StatCard label="Faculty" value={inst.data?.total_faculty ?? 0} />
        <StatCard label="Departments" value={inst.data?.total_departments ?? 0} />
        <StatCard label="Attendance" value={`${inst.data?.overall_attendance.percentage ?? 0}%`} tone={(inst.data?.overall_attendance.percentage ?? 100) < 75 ? "warning" : "success"} />
        <StatCard label="Open Sec Events" value={inst.data?.open_security_events ?? 0} tone={(inst.data?.open_security_events ?? 0) > 0 ? "danger" : "default"} />
      </div>

      <div className="flex flex-wrap items-center gap-2 mb-6">
        <span className="text-xs font-medium text-slate-500 mr-2">Export Reports:</span>
        {(["attendance_summary", "shortage_list"] as const).map((rt) =>
          (["csv", "xlsx", "pdf"] as const).map((fmt) => (
            <button
              key={`${rt}-${fmt}`}
              type="button"
              onClick={() => downloadReport(rt, fmt)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 text-xs font-medium hover:bg-slate-50 dark:hover:bg-navy-800"
            >
              <Download className="w-3.5 h-3.5" />
              {rt === "shortage_list" ? "Shortage" : "Summary"} ({fmt.toUpperCase()})
            </button>
          ))
        )}
      </div>

      <div className="grid lg:grid-cols-3 gap-6 mb-6">
        <div className="lg:col-span-2 rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-5">
          <h2 className="text-sm font-semibold mb-4">Department Attendance Comparison (%)</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={depts.data?.departments ?? []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="code" />
                <YAxis domain={[0, 100]} />
                <Tooltip />
                <Bar dataKey="attendance_percentage" fill="#4F46E5" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-5">
          <div className="flex items-center gap-2 mb-3">
            <MapPin className="w-4 h-4 text-brand" />
            <h2 className="text-sm font-semibold">Campus Geofences</h2>
          </div>
          <div className="space-y-3">
            {campuses.data?.items.map((c) => (
              <div key={c.id} className="p-3 rounded-lg bg-slate-50 dark:bg-navy-950 border border-slate-100 dark:border-navy-800">
                <div className="text-sm font-medium">{c.name}</div>
                <div className="text-xs text-slate-500 mt-1 space-y-1">
                  {c.geofences.map((g) => (
                    <div key={g.id}>• {g.name} ({g.geofence_type}{g.radius_meters ? `, ${g.radius_meters}m` : ""})</div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200 dark:border-navy-800 flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 text-amber-500" />
          <h2 className="text-sm font-semibold">Recent Security Events</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 dark:bg-navy-950 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3 text-left">Type</th>
                <th className="px-4 py-3 text-left">Severity</th>
                <th className="px-4 py-3 text-left">Description</th>
                <th className="px-4 py-3 text-left">Time</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
              {security.data?.items.map((e) => (
                <tr key={e.id}>
                  <td className="px-4 py-3 font-mono text-xs">{e.event_type}</td>
                  <td className="px-4 py-3">
                    <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                      e.severity === "high" || e.severity === "critical" ? "bg-red-50 text-red-700" : "bg-amber-50 text-amber-700"
                    }`}>{e.severity}</span>
                  </td>
                  <td className="px-4 py-3 text-xs">{e.description}</td>
                  <td className="px-4 py-3 text-xs text-slate-500">{new Date(e.created_at).toLocaleString()}</td>
                </tr>
              ))}
              {!security.data?.items.length && (
                <tr><td colSpan={4} className="px-4 py-8 text-center text-slate-500">No security events logged.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </AppShell>
  );
}
