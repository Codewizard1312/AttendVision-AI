"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { ShieldCheck, Lock, AlertCircle } from "lucide-react";
import { apiFetch, AuthUser, warmUpBackend } from "@/lib/api";
import { useAuth } from "@/components/providers";

interface LoginForm {
  email: string;
  password: string;
}

export default function LoginPage() {
  const { setSession } = useAuth();
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const { register, handleSubmit, formState: { isSubmitting } } = useForm<LoginForm>();

  useEffect(() => {
    warmUpBackend();
  }, []);

  const onSubmit = async (values: LoginForm) => {
    setError(null);
    try {
      const res = await apiFetch<{
        access_token: string;
        refresh_token: string;
        user: AuthUser;
      }>("/auth/login", {
        method: "POST",
        body: JSON.stringify(values),
      });
      setSession(res.access_token, res.refresh_token, res.user);
      if (res.user.roles.some((r) => ["college_admin", "hod", "super_admin"].includes(r))) {
        router.push("/admin");
      } else if (res.user.roles.includes("faculty")) {
        router.push("/faculty");
      } else {
        router.push("/student");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign-in failed");
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-navy-900 px-4">
      <div className="w-full max-w-md rounded-2xl bg-white dark:bg-navy-950 border border-slate-200 dark:border-navy-800 p-8 shadow-xl">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-11 h-11 rounded-xl bg-brand flex items-center justify-center">
            <ShieldCheck className="w-6 h-6 text-white" aria-hidden="true" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-slate-900 dark:text-white">AttendVision AI</h1>
            <p className="text-xs text-slate-500">Institution-Controlled Attendance Platform</p>
          </div>
        </div>

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          {error && (
            <div role="alert" className="flex items-start gap-2 rounded-lg bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-900 p-3 text-sm text-red-700 dark:text-red-300">
              <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <div>
            <label htmlFor="email" className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
              Institutional Email
            </label>
            <input
              id="email"
              type="email"
              required
              autoComplete="email"
              placeholder="name@college.edu"
              {...register("email")}
              className="w-full rounded-lg border border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-900 px-3.5 py-2.5 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-brand"
            />
          </div>

          <div>
            <label htmlFor="password" className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
              Password
            </label>
            <input
              id="password"
              type="password"
              required
              autoComplete="current-password"
              {...register("password")}
              className="w-full rounded-lg border border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-900 px-3.5 py-2.5 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-brand"
            />
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full rounded-lg bg-brand hover:bg-brand-hover text-white font-medium py-2.5 text-sm transition-colors disabled:opacity-60"
          >
            {isSubmitting ? "Signing in..." : "Sign in"}
          </button>
        </form>

        <div className="mt-6 flex items-start gap-2 text-xs text-slate-500 border-t border-slate-200 dark:border-navy-800 pt-4">
          <Lock className="w-4 h-4 shrink-0 mt-0.5 text-slate-400" aria-hidden="true" />
          <p>
            Public registration is disabled. Accounts are issued by your institution. Approved non-biometric attendance alternatives are always available.
          </p>
        </div>
      </div>
    </div>
  );
}
