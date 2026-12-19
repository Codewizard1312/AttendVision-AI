"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Building2, BookOpen, DoorOpen, Users, MapPin, Sliders, FileText, Cpu, CheckCircle2, AlertCircle, Upload,
} from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { apiFetch } from "@/lib/api";

type TabKey = "departments" | "subjects" | "classrooms" | "students" | "geofences" | "policies" | "audit" | "system";

const TABS: { key: TabKey; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
  { key: "departments", label: "Departments", icon: Building2 },
  { key: "subjects", label: "Subjects", icon: BookOpen },
  { key: "classrooms", label: "Classrooms", icon: DoorOpen },
  { key: "students", label: "Students", icon: Users },
  { key: "geofences", label: "Geofences", icon: MapPin },
  { key: "policies", label: "Policies", icon: Sliders },
  { key: "audit", label: "Audit & Deletion", icon: FileText },
  { key: "system", label: "System & Vision", icon: Cpu },
];

export default function AdminManagePage() {
  const qc = useQueryClient();
  const [tab, setTab] = useState<TabKey>("departments");
  const [feedback, setFeedback] = useState<{ kind: "ok" | "err"; text: string } | null>(null);

  const ok = (text: string) => setFeedback({ kind: "ok", text });
  const err = (e: unknown) => setFeedback({ kind: "err", text: e instanceof Error ? e.message : "Operation failed" });

  // Form states
  const [deptName, setDeptName] = useState("");
  const [deptCode, setDeptCode] = useState("");

  const [subDeptId, setSubDeptId] = useState("");
  const [subCode, setSubCode] = useState("");
  const [subName, setSubName] = useState("");
  const [subCredits, setSubCredits] = useState(3);

  const [roomCampusId, setRoomCampusId] = useState("");
  const [roomCode, setRoomCode] = useState("");
  const [roomName, setRoomName] = useState("");
  const [roomBuilding, setRoomBuilding] = useState("");
  const [roomCapacity, setRoomCapacity] = useState(60);

  const [gfCampusId, setGfCampusId] = useState("");
  const [gfName, setGfName] = useState("");
  const [gfLat, setGfLat] = useState("28.6139");
  const [gfLng, setGfLng] = useState("77.2090");
  const [gfRadius, setGfRadius] = useState("300");

  const [polMin, setPolMin] = useState("75");
  const [polLate, setPolLate] = useState(true);
  const [polRisk, setPolRisk] = useState("0.35");

  const [csvResult, setCsvResult] = useState<{ validated_rows: number; errors: { row: number; error: string }[]; note: string } | null>(null);

  // Queries
  const departments = useQuery({ queryKey: ["admin-depts"], queryFn: () => apiFetch<{ items: { id: string; code: string; name: string }[] }>("/admin/departments") });
  const subjects = useQuery({ queryKey: ["admin-subjects"], queryFn: () => apiFetch<{ items: { id: string; code: string; name: string; credits: number; subject_type: string }[] }>("/admin/subjects"), enabled: tab === "subjects" });
  const classrooms = useQuery({ queryKey: ["admin-rooms"], queryFn: () => apiFetch<{ items: { id: string; code: string; name: string; building: string | null; capacity: number }[] }>("/admin/classrooms"), enabled: tab === "classrooms" });
  const campuses = useQuery({ queryKey: ["admin-campuses"], queryFn: () => apiFetch<{ items: { id: string; name: string; code: string; geofences: { id: string; name: string; geofence_type: string; radius_meters: number | null; max_accuracy_meters: number }[] }[] }>("/location/campuses"), enabled: tab === "classrooms" || tab === "geofences" });
  const students = useQuery({ queryKey: ["admin-students"], queryFn: () => apiFetch<{ items: { id: string; full_name: string; email: string; roll_number: string; department: string; non_biometric_approved: boolean; status: string }[] }>("/admin/students"), enabled: tab === "students" });
  const policies = useQuery({ queryKey: ["admin-policies"], queryFn: () => apiFetch<{ items: { id: string; name: string; minimum_percentage: number; late_counts_as_present: boolean; max_risk_score_auto_approve: number; is_default: boolean }[] }>("/admin/policies"), enabled: tab === "policies" });
  const auditLogs = useQuery({ queryKey: ["admin-audit"], queryFn: () => apiFetch<{ items: { id: string; action: string; entity_type: string; details: Record<string, unknown> | null; created_at: string }[] }>("/admin/audit-logs"), enabled: tab === "audit" });
  const deletions = useQuery({ queryKey: ["admin-deletions"], queryFn: () => apiFetch<{ items: { id: string; user_id: string; scope: string; status: string; reason: string | null; created_at: string }[] }>("/admin/deletion-requests"), enabled: tab === "audit" });
  const ready = useQuery({ queryKey: ["system-ready"], queryFn: () => apiFetch<{ status: string; database: string; vision_service: string; lightweight_mode: boolean; vision_details: { face_model_loaded: boolean; passive_liveness_loaded: boolean; active_model_version: string } | null }>("/ready"), enabled: tab === "system", refetchInterval: 10_000 });

  // Mutations
  const createDept = useMutation({
    mutationFn: () => apiFetch("/admin/departments", { method: "POST", body: JSON.stringify({ name: deptName, code: deptCode }) }),
    onSuccess: () => { setDeptName(""); setDeptCode(""); ok("Department created."); qc.invalidateQueries({ queryKey: ["admin-depts"] }); },
    onError: err,
  });

  const createSub = useMutation({
    mutationFn: () => apiFetch("/admin/subjects", { method: "POST", body: JSON.stringify({ department_id: subDeptId, code: subCode, name: subName, credits: subCredits }) }),
    onSuccess: () => { setSubCode(""); setSubName(""); ok("Subject created."); qc.invalidateQueries({ queryKey: ["admin-subjects"] }); },
    onError: err,
  });

  const createRoom = useMutation({
    mutationFn: () => apiFetch("/admin/classrooms", { method: "POST", body: JSON.stringify({ campus_id: roomCampusId, code: roomCode, name: roomName, building: roomBuilding || null, capacity: roomCapacity }) }),
    onSuccess: () => { setRoomCode(""); setRoomName(""); setRoomBuilding(""); ok("Classroom created."); qc.invalidateQueries({ queryKey: ["admin-rooms"] }); },
    onError: err,
  });

  const createGeofence = useMutation({
    mutationFn: () => apiFetch("/location/geofences", { method: "POST", body: JSON.stringify({ campus_id: gfCampusId, name: gfName, geofence_type: "circle", center_latitude: parseFloat(gfLat), center_longitude: parseFloat(gfLng), radius_meters: parseFloat(gfRadius), max_accuracy_meters: 100 }) }),
    onSuccess: () => { setGfName(""); ok("Circular campus geofence created."); qc.invalidateQueries({ queryKey: ["admin-campuses"] }); },
    onError: err,
  });

  const savePolicy = useMutation({
    mutationFn: () => apiFetch("/admin/policies", { method: "POST", body: JSON.stringify({ name: "Default Institution Policy", minimum_percentage: parseFloat(polMin), late_counts_as_present: polLate, late_weight: 1.0, max_risk_score_auto_approve: parseFloat(polRisk) }) }),
    onSuccess: () => { ok("Attendance policy updated."); qc.invalidateQueries({ queryKey: ["admin-policies"] }); },
    onError: err,
  });

  const uploadCsv = async (file: File) => {
    setFeedback(null);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await apiFetch<{ validated_rows: number; errors: { row: number; error: string }[]; note: string }>("/admin/students/import", { method: "POST", body: fd });
      setCsvResult(res);
      ok(`Validated ${res.validated_rows} CSV row(s).`);
    } catch (e) {
      err(e);
    }
  };

  const inputCls = "w-full rounded-lg border border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-950 px-3 py-2 text-sm";

  return (
    <AppShell title="Campus Management" subtitle="CRUD administration for departments, subjects, classrooms, students, geofences, policies, audit logs, and live Vision health">
      <div className="flex flex-wrap gap-2 mb-6" role="tablist" aria-label="Admin sections">
        {TABS.map(({ key, label, icon: Icon }) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={tab === key}
            onClick={() => { setTab(key); setFeedback(null); }}
            className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-sm font-medium border transition-colors ${
              tab === key
                ? "bg-brand text-white border-brand"
                : "bg-white dark:bg-navy-900 border-slate-200 dark:border-navy-800 text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-navy-800"
            }`}
          >
            <Icon className="w-4 h-4" />
            {label}
          </button>
        ))}
      </div>

      {feedback && (
        <div role="status" className={`mb-5 flex items-center gap-2 rounded-lg px-4 py-2.5 text-sm border ${
          feedback.kind === "ok"
            ? "bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-900 text-emerald-700 dark:text-emerald-300"
            : "bg-red-50 dark:bg-red-950/40 border-red-200 dark:border-red-900 text-red-700 dark:text-red-300"
        }`}>
          {feedback.kind === "ok" ? <CheckCircle2 className="w-4 h-4" /> : <AlertCircle className="w-4 h-4" />}
          <span>{feedback.text}</span>
        </div>
      )}

      {tab === "departments" && (
        <div className="grid lg:grid-cols-3 gap-6">
          <form onSubmit={(e) => { e.preventDefault(); createDept.mutate(); }} className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-5 space-y-3 h-fit">
            <h2 className="text-sm font-semibold">Add Department</h2>
            <input required placeholder="Code (e.g. CSE-DS)" value={deptCode} onChange={(e) => setDeptCode(e.target.value)} className={inputCls} />
            <input required placeholder="Department Name" value={deptName} onChange={(e) => setDeptName(e.target.value)} className={inputCls} />
            <button type="submit" disabled={createDept.isPending} className="w-full rounded-lg bg-brand text-white py-2 text-sm font-medium disabled:opacity-50">Create Department</button>
          </form>
          <div className="lg:col-span-2 rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 overflow-hidden">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 dark:bg-navy-950 text-xs uppercase text-slate-500"><tr><th className="px-4 py-3 text-left">Code</th><th className="px-4 py-3 text-left">Name</th></tr></thead>
              <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
                {departments.data?.items.map((d) => <tr key={d.id}><td className="px-4 py-3 font-mono text-xs">{d.code}</td><td className="px-4 py-3">{d.name}</td></tr>)}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "subjects" && (
        <div className="grid lg:grid-cols-3 gap-6">
          <form onSubmit={(e) => { e.preventDefault(); createSub.mutate(); }} className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-5 space-y-3 h-fit">
            <h2 className="text-sm font-semibold">Add Subject</h2>
            <select required value={subDeptId} onChange={(e) => setSubDeptId(e.target.value)} className={inputCls}>
              <option value="">Select department</option>
              {departments.data?.items.map((d) => <option key={d.id} value={d.id}>{d.code} — {d.name}</option>)}
            </select>
            <input required placeholder="Code (e.g. AI401)" value={subCode} onChange={(e) => setSubCode(e.target.value)} className={inputCls} />
            <input required placeholder="Subject Name" value={subName} onChange={(e) => setSubName(e.target.value)} className={inputCls} />
            <input type="number" min={1} max={10} value={subCredits} onChange={(e) => setSubCredits(Number(e.target.value))} className={inputCls} />
            <button type="submit" disabled={createSub.isPending} className="w-full rounded-lg bg-brand text-white py-2 text-sm font-medium disabled:opacity-50">Create Subject</button>
          </form>
          <div className="lg:col-span-2 rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 overflow-hidden">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 dark:bg-navy-950 text-xs uppercase text-slate-500"><tr><th className="px-4 py-3 text-left">Code</th><th className="px-4 py-3 text-left">Name</th><th className="px-4 py-3 text-left">Credits</th><th className="px-4 py-3 text-left">Type</th></tr></thead>
              <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
                {subjects.data?.items.map((s) => <tr key={s.id}><td className="px-4 py-3 font-mono text-xs">{s.code}</td><td className="px-4 py-3">{s.name}</td><td className="px-4 py-3">{s.credits}</td><td className="px-4 py-3 capitalize">{s.subject_type}</td></tr>)}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "classrooms" && (
        <div className="grid lg:grid-cols-3 gap-6">
          <form onSubmit={(e) => { e.preventDefault(); createRoom.mutate(); }} className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-5 space-y-3 h-fit">
            <h2 className="text-sm font-semibold">Add Classroom</h2>
            <select required value={roomCampusId} onChange={(e) => setRoomCampusId(e.target.value)} className={inputCls}>
              <option value="">Select campus</option>
              {campuses.data?.items.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
            <input required placeholder="Code (e.g. B-204)" value={roomCode} onChange={(e) => setRoomCode(e.target.value)} className={inputCls} />
            <input required placeholder="Room Name" value={roomName} onChange={(e) => setRoomName(e.target.value)} className={inputCls} />
            <input placeholder="Building" value={roomBuilding} onChange={(e) => setRoomBuilding(e.target.value)} className={inputCls} />
            <input type="number" min={5} max={500} value={roomCapacity} onChange={(e) => setRoomCapacity(Number(e.target.value))} className={inputCls} />
            <button type="submit" disabled={createRoom.isPending} className="w-full rounded-lg bg-brand text-white py-2 text-sm font-medium disabled:opacity-50">Create Classroom</button>
          </form>
          <div className="lg:col-span-2 rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 overflow-hidden">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 dark:bg-navy-950 text-xs uppercase text-slate-500"><tr><th className="px-4 py-3 text-left">Code</th><th className="px-4 py-3 text-left">Name</th><th className="px-4 py-3 text-left">Building</th><th className="px-4 py-3 text-left">Capacity</th></tr></thead>
              <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
                {classrooms.data?.items.map((r) => <tr key={r.id}><td className="px-4 py-3 font-mono text-xs">{r.code}</td><td className="px-4 py-3">{r.name}</td><td className="px-4 py-3">{r.building ?? "—"}</td><td className="px-4 py-3">{r.capacity}</td></tr>)}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "students" && (
        <div className="space-y-6">
          <div className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-5 flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="text-sm font-semibold">Validate Student CSV Import</h2>
              <p className="text-xs text-slate-500">Required columns: email, full_name, roll_number, enrollment_number</p>
            </div>
            <label className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-brand text-white text-sm font-medium cursor-pointer hover:bg-brand-hover">
              <Upload className="w-4 h-4" />
              Select CSV
              <input type="file" accept=".csv" className="sr-only" onChange={(e) => { const f = e.target.files?.[0]; if (f) uploadCsv(f); }} />
            </label>
          </div>
          {csvResult && (
            <div className="rounded-xl bg-slate-50 dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-4 text-xs">
              <strong>Validated:</strong> {csvResult.validated_rows} rows | <strong>Errors:</strong> {csvResult.errors.length} — {csvResult.note}
            </div>
          )}
          <div className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 dark:bg-navy-950 text-xs uppercase text-slate-500"><tr><th className="px-4 py-3 text-left">Roll No</th><th className="px-4 py-3 text-left">Name</th><th className="px-4 py-3 text-left">Email</th><th className="px-4 py-3 text-left">Dept</th><th className="px-4 py-3 text-left">Alt Policy</th></tr></thead>
              <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
                {students.data?.items.map((s) => (
                  <tr key={s.id}>
                    <td className="px-4 py-3 font-mono text-xs">{s.roll_number}</td>
                    <td className="px-4 py-3 font-medium">{s.full_name}</td>
                    <td className="px-4 py-3 text-xs">{s.email}</td>
                    <td className="px-4 py-3">{s.department}</td>
                    <td className="px-4 py-3 text-xs">{s.non_biometric_approved ? "Non-biometric OK" : "Standard"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "geofences" && (
        <div className="grid lg:grid-cols-3 gap-6">
          <form onSubmit={(e) => { e.preventDefault(); createGeofence.mutate(); }} className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-5 space-y-3 h-fit">
            <h2 className="text-sm font-semibold">Add Circular Geofence</h2>
            <select required value={gfCampusId} onChange={(e) => setGfCampusId(e.target.value)} className={inputCls}>
              <option value="">Select campus</option>
              {campuses.data?.items.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
            <input required placeholder="Geofence Name" value={gfName} onChange={(e) => setGfName(e.target.value)} className={inputCls} />
            <div className="grid grid-cols-2 gap-2">
              <input required type="number" step="any" placeholder="Latitude" value={gfLat} onChange={(e) => setGfLat(e.target.value)} className={inputCls} />
              <input required type="number" step="any" placeholder="Longitude" value={gfLng} onChange={(e) => setGfLng(e.target.value)} className={inputCls} />
            </div>
            <input required type="number" min={10} placeholder="Radius (meters)" value={gfRadius} onChange={(e) => setGfRadius(e.target.value)} className={inputCls} />
            <button type="submit" disabled={createGeofence.isPending} className="w-full rounded-lg bg-brand text-white py-2 text-sm font-medium disabled:opacity-50">Create Geofence</button>
          </form>
          <div className="lg:col-span-2 space-y-3">
            {campuses.data?.items.map((c) => (
              <div key={c.id} className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-5">
                <h3 className="text-sm font-semibold mb-2">{c.name} ({c.code})</h3>
                <div className="space-y-2">
                  {c.geofences.map((g) => (
                    <div key={g.id} className="flex items-center justify-between p-3 rounded-lg bg-slate-50 dark:bg-navy-950 text-xs">
                      <span className="font-medium">{g.name}</span>
                      <span className="text-slate-500">{g.geofence_type} · {g.radius_meters ?? "polygon"}m · max acc {g.max_accuracy_meters}m</span>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "policies" && (
        <div className="grid lg:grid-cols-2 gap-6">
          <form onSubmit={(e) => { e.preventDefault(); savePolicy.mutate(); }} className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-5 space-y-4">
            <h2 className="text-sm font-semibold">Update Default Attendance Policy</h2>
            <div>
              <label className="block text-xs text-slate-500 mb-1">Minimum Required Attendance (%)</label>
              <input type="number" step="0.5" min={0} max={100} value={polMin} onChange={(e) => setPolMin(e.target.value)} className={inputCls} />
            </div>
            <div>
              <label className="block text-xs text-slate-500 mb-1">Max Risk Score for Auto-Approval (0.0 – 1.0)</label>
              <input type="number" step="0.05" min={0} max={1} value={polRisk} onChange={(e) => setPolRisk(e.target.value)} className={inputCls} />
            </div>
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={polLate} onChange={(e) => setPolLate(e.target.checked)} />
              Count Late attendance as Present
            </label>
            <button type="submit" disabled={savePolicy.isPending} className="rounded-lg bg-brand text-white px-4 py-2 text-sm font-medium disabled:opacity-50">Save Policy</button>
          </form>
          <div className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-5 space-y-3">
            <h2 className="text-sm font-semibold">Current Policies</h2>
            {policies.data?.items.map((p) => (
              <div key={p.id} className="p-3 rounded-lg bg-slate-50 dark:bg-navy-950 text-xs space-y-1">
                <div className="font-semibold">{p.name} {p.is_default ? "(Default)" : ""}</div>
                <div>Min: {p.minimum_percentage}% · Late=Present: {String(p.late_counts_as_present)} · Max Risk: {p.max_risk_score_auto_approve}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "audit" && (
        <div className="space-y-6">
          <div className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 overflow-x-auto">
            <div className="px-5 py-3 border-b border-slate-200 dark:border-navy-800 text-sm font-semibold">Audit Trail</div>
            <table className="w-full text-sm">
              <thead className="bg-slate-50 dark:bg-navy-950 text-xs uppercase text-slate-500"><tr><th className="px-4 py-2 text-left">Action</th><th className="px-4 py-2 text-left">Entity</th><th className="px-4 py-2 text-left">Time</th></tr></thead>
              <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
                {auditLogs.data?.items.map((a) => (
                  <tr key={a.id}><td className="px-4 py-2 font-mono text-xs">{a.action}</td><td className="px-4 py-2 text-xs">{a.entity_type}</td><td className="px-4 py-2 text-xs text-slate-500">{new Date(a.created_at).toLocaleString()}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 overflow-x-auto">
            <div className="px-5 py-3 border-b border-slate-200 dark:border-navy-800 text-sm font-semibold">Biometric Data Deletion Requests</div>
            <table className="w-full text-sm">
              <thead className="bg-slate-50 dark:bg-navy-950 text-xs uppercase text-slate-500"><tr><th className="px-4 py-2 text-left">Scope</th><th className="px-4 py-2 text-left">Status</th><th className="px-4 py-2 text-left">Reason</th></tr></thead>
              <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
                {deletions.data?.items.map((r) => (
                  <tr key={r.id}><td className="px-4 py-2 text-xs">{r.scope}</td><td className="px-4 py-2 text-xs font-medium">{r.status}</td><td className="px-4 py-2 text-xs">{r.reason ?? "—"}</td></tr>
                ))}
                {!deletions.data?.items.length && <tr><td colSpan={3} className="px-4 py-6 text-center text-xs text-slate-500">No deletion requests recorded.</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "system" && (
        <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-5">
            <div className="text-xs uppercase text-slate-500">API Status</div>
            <div className={`mt-2 text-xl font-bold ${ready.data?.status === "ready" ? "text-emerald-600" : "text-amber-600"}`}>{ready.data?.status ?? "checking..."}</div>
          </div>
          <div className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-5">
            <div className="text-xs uppercase text-slate-500">Database</div>
            <div className="mt-2 text-xl font-bold">{ready.data?.database ?? "checking..."}</div>
          </div>
          <div className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-5">
            <div className="text-xs uppercase text-slate-500">Vision Service</div>
            <div className={`mt-2 text-xl font-bold ${ready.data?.vision_service === "ready" ? "text-emerald-600" : "text-red-600"}`}>{ready.data?.vision_service ?? "checking..."}</div>
          </div>
          <div className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-5">
            <div className="text-xs uppercase text-slate-500">ONNX Models Loaded</div>
            <div className="mt-2 text-sm font-medium space-y-1">
              <div>YuNet + SFace: <strong>{ready.data?.vision_details?.face_model_loaded ? "YES" : "NO"}</strong></div>
              <div>MiniFASNetV2: <strong>{ready.data?.vision_details?.passive_liveness_loaded ? "YES" : "NO"}</strong></div>
              <div className="text-xs text-slate-500">{ready.data?.vision_details?.active_model_version ?? ""}</div>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
