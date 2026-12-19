"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Camera, CameraOff, CheckCircle2, AlertTriangle, Trash2, ShieldCheck, RefreshCw } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { apiFetch } from "@/lib/api";

interface EnrollResult {
  accepted: boolean;
  enrollment_id: string;
  template_version?: number;
  model_version?: string;
  sample_count?: number;
  issues?: string[];
  quality_reports?: {
    passed: boolean;
    brightness: number;
    contrast: number;
    blur_score: number;
    issues: string[];
    feedback: string[];
  }[];
}

interface VerifyResult {
  decision: string;
  status: string;
  risk_score: number;
  location_passed: boolean;
  proximity_passed: boolean;
  identity_passed: boolean;
  passive_liveness_passed: boolean;
  active_liveness_passed: boolean;
  reason_codes: string[];
}

export default function LiveCameraPage() {
  const qc = useQueryClient();
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);

  const [cameraActive, setCameraActive] = useState(false);
  const [cameraError, setCameraError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [enrollResult, setEnrollResult] = useState<EnrollResult | null>(null);
  const [verifyResult, setVerifyResult] = useState<VerifyResult | null>(null);
  const [consentChecked, setConsentChecked] = useState(false);
  const [sessionId, setSessionId] = useState("");
  const [qrToken, setQrToken] = useState("");
  const [mode, setMode] = useState<"enroll" | "verify">("enroll");

  const bioStatus = useQuery({
    queryKey: ["bio-status-cam"],
    queryFn: () => apiFetch<{ enrolled: boolean; template_version: number | null; embedding_dim: number | null; consent_given: boolean; non_biometric_approved: boolean }>("/biometrics/enrollment/status"),
    retry: false,
  });

  const activeSessions = useQuery({
    queryKey: ["active-sessions-cam"],
    queryFn: () => apiFetch<{ items: { id: string; subject_code: string; subject_name: string }[] }>("/attendance/sessions/active"),
    retry: false,
  });

  const stopCamera = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    setCameraActive(false);
  }, []);

  useEffect(() => {
    return () => stopCamera();
  }, [stopCamera]);

  const startCamera = async () => {
    setCameraError(null);
    if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia) {
      setCameraError("Webcam API unavailable. Use HTTPS or localhost in a modern browser.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user", width: { ideal: 640 }, height: { ideal: 480 } },
        audio: false,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }
      setCameraActive(true);
    } catch (e) {
      setCameraError(e instanceof Error ? e.message : "Camera permission denied.");
    }
  };

  const captureBurst = async (count = 4, delayMs = 350): Promise<string[]> => {
    const video = videoRef.current;
    if (!video || !cameraActive || video.videoWidth === 0) {
      throw new Error("Start the webcam first before capturing live frames.");
    }
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new Error("Canvas context unavailable.");
    const frames: string[] = [];
    for (let i = 0; i < count; i++) {
      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
      frames.push(canvas.toDataURL("image/jpeg", 0.9));
      if (i < count - 1) await new Promise((r) => setTimeout(r, delayMs));
    }
    return frames;
  };

  const runEnrollment = async () => {
    setBusy(true);
    setEnrollResult(null);
    setStatusMsg(null);
    try {
      if (!bioStatus.data?.consent_given) {
        if (!consentChecked) {
          throw new Error("Confirm the biometric privacy notice checkbox first.");
        }
        await apiFetch("/biometrics/privacy-consent", {
          method: "POST",
          body: JSON.stringify({ consent_given: true, alternative_requested: false }),
        });
      }
      const start = await apiFetch<{ enrollment_id: string }>("/biometrics/enrollment/start", { method: "POST" });
      setStatusMsg("Capturing 4 live webcam frames for quality & single-face validation...");
      const frames = await captureBurst(4, 350);
      const res = await apiFetch<EnrollResult>("/biometrics/enrollment/complete", {
        method: "POST",
        body: JSON.stringify({ enrollment_id: start.enrollment_id, frames_base64: frames }),
      });
      setEnrollResult(res);
      setStatusMsg(res.accepted ? "Enrollment complete! Encrypted template saved; raw frames discarded." : "Enrollment rejected — review quality or face detection feedback below.");
      qc.invalidateQueries({ queryKey: ["bio-status-cam"] });
    } catch (e) {
      setStatusMsg(e instanceof Error ? e.message : "Enrollment failed.");
    } finally {
      setBusy(false);
    }
  };

  const runVerificationTest = async () => {
    setBusy(true);
    setVerifyResult(null);
    setStatusMsg(null);
    try {
      if (!sessionId) throw new Error("Select an active attendance session.");
      const ch = await apiFetch<{ challenge_id: string; nonce: string; challenge_steps: string[] }>("/attendance/challenges", {
        method: "POST",
        body: JSON.stringify({ attendance_session_id: sessionId }),
      });
      setStatusMsg(`Challenge issued (${ch.challenge_steps.join(" → ")}). Capturing live frames...`);
      const frames = await captureBurst(4, 350);

      let lat: number | null = null;
      let lng: number | null = null;
      let acc: number | null = null;
      if (navigator.geolocation) {
        try {
          const pos = await new Promise<GeolocationPosition>((resolve, reject) =>
            navigator.geolocation.getCurrentPosition(resolve, reject, { enableHighAccuracy: true, timeout: 6000 })
          );
          lat = pos.coords.latitude;
          lng = pos.coords.longitude;
          acc = pos.coords.accuracy;
        } catch {
          // Leave null; backend will report LOCATION_MISSING accurately
        }
      }

      const res = await apiFetch<VerifyResult>("/attendance/verify", {
        method: "POST",
        body: JSON.stringify({
          attendance_session_id: sessionId,
          challenge_id: ch.challenge_id,
          nonce: ch.nonce,
          qr_token: qrToken.trim() || null,
          latitude: lat,
          longitude: lng,
          accuracy_meters: acc,
          frames_base64: frames,
          challenge_observations: [],
        }),
      });
      setVerifyResult(res);
      setStatusMsg(`Verification completed: decision=${res.decision} (status=${res.status})`);
    } catch (e) {
      setStatusMsg(e instanceof Error ? e.message : "Verification request failed.");
    } finally {
      setBusy(false);
    }
  };

  const deleteTemplate = async () => {
    setBusy(true);
    try {
      const res = await apiFetch<{ deleted_templates: number }>("/biometrics/templates/me", { method: "DELETE" });
      setStatusMsg(`Deleted ${res.deleted_templates} biometric template(s). Non-biometric alternative enabled.`);
      setEnrollResult(null);
      qc.invalidateQueries({ queryKey: ["bio-status-cam"] });
    } catch (e) {
      setStatusMsg(e instanceof Error ? e.message : "Failed to delete templates.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <AppShell title="Live Camera Enrollment & Verification" subtitle="Browser webcam test harness wired to real YuNet + SFace + MiniFASNetV2 ONNX models (no file uploads allowed)">
      <div className="flex gap-2 mb-6">
        <button
          type="button"
          onClick={() => setMode("enroll")}
          className={`px-4 py-2 rounded-lg text-sm font-medium border ${mode === "enroll" ? "bg-brand text-white border-brand" : "bg-white dark:bg-navy-900 border-slate-200 dark:border-navy-800"}`}
        >
          1. Face Enrollment
        </button>
        <button
          type="button"
          onClick={() => setMode("verify")}
          className={`px-4 py-2 rounded-lg text-sm font-medium border ${mode === "verify" ? "bg-brand text-white border-brand" : "bg-white dark:bg-navy-900 border-slate-200 dark:border-navy-800"}`}
        >
          2. Live Verification Test
        </button>
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        {/* Left: Webcam preview */}
        <div className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Trusted Live Webcam Feed</h2>
            <div className="flex gap-2">
              {!cameraActive ? (
                <button type="button" onClick={startCamera} className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-brand text-white text-xs font-medium">
                  <Camera className="w-3.5 h-3.5" /> Start Camera
                </button>
              ) : (
                <button type="button" onClick={stopCamera} className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-red-300 text-red-700 text-xs font-medium">
                  <CameraOff className="w-3.5 h-3.5" /> Stop Camera
                </button>
              )}
            </div>
          </div>

          <div className="relative aspect-[4/3] w-full overflow-hidden rounded-xl bg-navy-950 flex items-center justify-center">
            <video ref={videoRef} playsInline muted className="w-full h-full object-cover scale-x-[-1]" />
            {/* Face positioning oval overlay */}
            <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
              <div className="w-48 h-60 rounded-[50%] border-2 border-dashed border-white/70" />
            </div>
            {!cameraActive && (
              <div className="absolute inset-0 flex flex-col items-center justify-center text-slate-300 text-sm px-6 text-center bg-navy-950/90">
                <Camera className="w-8 h-8 mb-2 opacity-60" />
                <span>Click &ldquo;Start Camera&rdquo; to preview your webcam. Gallery/file uploads are intentionally disabled.</span>
              </div>
            )}
          </div>

          {cameraError && (
            <div className="flex items-start gap-2 rounded-lg bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-900 p-3 text-xs text-red-700 dark:text-red-300">
              <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{cameraError}</span>
            </div>
          )}

          <p className="text-xs text-slate-500 flex items-start gap-2">
            <ShieldCheck className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
            <span>Raw frames are processed in memory by the Vision service and discarded immediately. Only encrypted 128-d numeric templates are stored on enrollment.</span>
          </p>
        </div>

        {/* Right: Controls & real server feedback */}
        <div className="space-y-4">
          <div className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-5 text-sm">
            <div className="flex items-center justify-between">
              <span className="font-semibold">Enrollment Status</span>
              <button type="button" onClick={() => bioStatus.refetch()} className="p-1 rounded hover:bg-slate-100 dark:hover:bg-navy-800" aria-label="Refresh status">
                <RefreshCw className="w-3.5 h-3.5 text-slate-500" />
              </button>
            </div>
            <div className="mt-2 text-xs text-slate-600 dark:text-slate-300 space-y-1">
              <div>Template Enrolled: <strong>{bioStatus.data?.enrolled ? `Yes (v${bioStatus.data.template_version}, ${bioStatus.data.embedding_dim}-d)` : "No"}</strong></div>
              <div>Privacy Consent: <strong>{bioStatus.data?.consent_given ? "Granted" : "Not granted"}</strong></div>
              <div>Non-Biometric Alternative: <strong>{bioStatus.data?.non_biometric_approved ? "Approved" : "Not requested"}</strong></div>
            </div>
          </div>

          {mode === "enroll" ? (
            <div className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-5 space-y-4">
              <h2 className="text-sm font-semibold">Live Biometric Enrollment</h2>
              {!bioStatus.data?.consent_given && (
                <label className="flex items-start gap-2 text-xs text-slate-600 dark:text-slate-300">
                  <input type="checkbox" checked={consentChecked} onChange={(e) => setConsentChecked(e.target.checked)} className="mt-0.5" />
                  <span>I consent to 1:1 facial template generation strictly for attendance verification. I may revoke consent and delete my template at any time without penalty.</span>
                </label>
              )}
              <button
                type="button"
                disabled={busy || !cameraActive}
                onClick={runEnrollment}
                className="w-full rounded-lg bg-brand hover:bg-brand-hover text-white py-2.5 text-sm font-medium disabled:opacity-50"
              >
                {busy ? "Processing live frames..." : "Capture 4 Frames & Enroll"}
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={deleteTemplate}
                className="w-full inline-flex items-center justify-center gap-1.5 rounded-lg border border-red-300 text-red-700 py-2 text-xs font-medium hover:bg-red-50 disabled:opacity-50"
              >
                <Trash2 className="w-3.5 h-3.5" /> Delete My Biometric Template
              </button>
            </div>
          ) : (
            <div className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-5 space-y-3">
              <h2 className="text-sm font-semibold">Live Attendance Verification Test</h2>
              <select value={sessionId} onChange={(e) => setSessionId(e.target.value)} className="w-full rounded-lg border border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-950 px-3 py-2 text-sm">
                <option value="">Select active attendance session</option>
                {activeSessions.data?.items.map((s) => (
                  <option key={s.id} value={s.id}>{s.subject_code} — {s.subject_name}</option>
                ))}
              </select>
              <input placeholder="Classroom QR Token (from Faculty dashboard)" value={qrToken} onChange={(e) => setQrToken(e.target.value)} className="w-full rounded-lg border border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-950 px-3 py-2 text-sm font-mono text-xs" />
              <button
                type="button"
                disabled={busy || !cameraActive}
                onClick={runVerificationTest}
                className="w-full rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white py-2.5 text-sm font-medium disabled:opacity-50"
              >
                {busy ? "Verifying..." : "Capture & Verify Live Attendance"}
              </button>
            </div>
          )}

          {statusMsg && (
            <div role="status" className="rounded-xl bg-slate-50 dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-4 text-xs flex items-start gap-2">
              <CheckCircle2 className="w-4 h-4 text-brand shrink-0 mt-0.5" />
              <span>{statusMsg}</span>
            </div>
          )}

          {enrollResult && (
            <div className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-4 text-xs space-y-2">
              <div className="font-semibold">Enrollment Result: {enrollResult.accepted ? "ACCEPTED" : "REJECTED"}</div>
              {enrollResult.issues && enrollResult.issues.length > 0 && <div>Issues: <code className="text-red-600">{enrollResult.issues.join(", ")}</code></div>}
              {enrollResult.quality_reports?.[0] && (
                <div>Quality: brightness={enrollResult.quality_reports[0].brightness} · contrast={enrollResult.quality_reports[0].contrast} · blur={enrollResult.quality_reports[0].blur_score}</div>
              )}
            </div>
          )}

          {verifyResult && (
            <div className="rounded-xl bg-white dark:bg-navy-900 border border-slate-200 dark:border-navy-800 p-4 text-xs space-y-1">
              <div className="font-semibold">Server Decision: {verifyResult.decision.toUpperCase()} (risk={verifyResult.risk_score})</div>
              <div>Face Match: <strong>{String(verifyResult.identity_passed)}</strong> · Passive Liveness: <strong>{String(verifyResult.passive_liveness_passed)}</strong> · Active Liveness: <strong>{String(verifyResult.active_liveness_passed)}</strong></div>
              <div>GPS Geofence: <strong>{String(verifyResult.location_passed)}</strong> · Classroom QR: <strong>{String(verifyResult.proximity_passed)}</strong></div>
              {verifyResult.reason_codes.length > 0 && <div>Reasons: <code>{verifyResult.reason_codes.join(", ")}</code></div>}
            </div>
          )}
        </div>
      </div>
    </AppShell>
  );
}
