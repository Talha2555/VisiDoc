"use client";

import React, { useState } from "react";
import { useAuth } from "@/lib/auth-context";
import { BookOpen, ShieldCheck, ArrowRight, Loader2, Info } from "lucide-react";

function ArchivalVLogo({ className = "w-12 h-12" }: { className?: string }) {
  return (
    <svg
      className={className}
      viewBox="0 0 32 32"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
    >
      <rect width="32" height="32" rx="7" fill="#0F766E" />
      <rect x="0.5" y="0.5" width="31" height="31" rx="6.5" stroke="#FAF4EB" strokeOpacity="0.2" strokeWidth="1" />
      <path d="M6.5 20.5L16 25.5L25.5 20.5" stroke="#FAF4EB" strokeOpacity="0.3" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M8 23.5L16 27.5L24 23.5" stroke="#B8862E" strokeOpacity="0.6" strokeWidth="1" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M8.5 7.5H13M10.75 7.5L15.8 22H17.2L11.75 7.5" fill="#FFFFFF" />
      <path d="M8.5 7.5H13" stroke="#FFFFFF" strokeWidth="1.2" strokeLinecap="round" />
      <path d="M15.8 22L22.5 7.5H25M21 7.5H25" stroke="#B8862E" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx="23.5" cy="7.5" r="1.5" fill="#FAF4EB" />
    </svg>
  );
}

export default function LoginPage() {
  const { login, register } = useAuth();
  const [isRegister, setIsRegister] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);

    try {
      if (isRegister) {
        await register(email, password);
      } else {
        await login(email, password);
      }
    } catch (err: unknown) {
      if (err instanceof Error) {
        setError(err.message);
      } else {
        setError("An unexpected authentication error occurred.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F5F6F8] flex flex-col justify-center items-center px-4 py-12">
      <div className="w-full max-w-md">
        {/* Brand Header */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center mb-3">
            <ArchivalVLogo className="w-12 h-12 shadow-sm" />
          </div>
          <h1 className="font-serif text-3xl md:text-4xl font-semibold text-[#1F2A44] tracking-tight">
            VisiDoc
          </h1>
          <p className="text-xs uppercase tracking-widest text-[#57657E] mt-1 font-mono font-medium">
            Archival Research & Document Intelligence
          </p>
        </div>

        {/* Card */}
        <div className="bg-white border border-[#D9DEE7] rounded-md p-8 shadow-sm">
          {/* Mode Switcher */}
          <div className="flex border-b border-[#D9DEE7] mb-6">
            <button
              type="button"
              onClick={() => {
                setIsRegister(false);
                setError(null);
              }}
              className={`flex-1 pb-3 text-sm font-medium transition-colors text-center ${
                !isRegister
                  ? "text-[#0F766E] border-b-2 border-[#0F766E] font-semibold"
                  : "text-[#57657E] hover:text-[#1F2A44]"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setIsRegister(true);
                setError(null);
              }}
              className={`flex-1 pb-3 text-sm font-medium transition-colors text-center ${
                isRegister
                  ? "text-[#0F766E] border-b-2 border-[#0F766E] font-semibold"
                  : "text-[#57657E] hover:text-[#1F2A44]"
              }`}
            >
              Register
            </button>
          </div>

          {error && (
            (error.toLowerCase().includes("registration is disabled") ||
              error.toLowerCase().includes("public registration") ||
              error.toLowerCase().includes("registrations are currently closed")) ? (
              <div
                id="registration-closed-alert"
                className="mb-5 p-3.5 bg-[#FAF4EB] border border-[#B8862E]/40 rounded-md text-xs shadow-xs"
              >
                <div className="flex items-start gap-2.5">
                  <Info className="w-4 h-4 text-[#B8862E] shrink-0 mt-0.5" />
                  <div className="space-y-1">
                    <p className="font-semibold text-[#1F2A44] font-mono uppercase tracking-wider text-[11px]">
                      New Registrations Closed
                    </p>
                    <p className="text-[#57657E] leading-relaxed">
                      Public self-registration is currently paused. Please reach out or send a DM for researcher access.
                    </p>
                  </div>
                </div>
              </div>
            ) : (
              <div className="mb-4 p-3 bg-red-50 border border-red-200 text-red-700 text-xs rounded">
                {error}
              </div>
            )
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs uppercase font-mono tracking-wider font-semibold text-[#1F2A44] mb-1.5">
                Institutional Email
              </label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="scholar@university.edu"
                className="w-full px-3 py-2 text-sm border border-[#D9DEE7] rounded focus:outline-none focus:border-[#0F766E] focus:ring-1 focus:ring-[#0F766E] transition-all text-[#1F2A44] bg-[#F5F6F8]/50"
              />
            </div>

            <div>
              <label className="block text-xs uppercase font-mono tracking-wider font-semibold text-[#1F2A44] mb-1.5">
                Passphrase
              </label>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••••••"
                className="w-full px-3 py-2 text-sm border border-[#D9DEE7] rounded focus:outline-none focus:border-[#0F766E] focus:ring-1 focus:ring-[#0F766E] transition-all text-[#1F2A44] bg-[#F5F6F8]/50"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full mt-2 inline-flex items-center justify-center py-2.5 px-4 bg-[#0F766E] hover:bg-[#09534E] text-white text-sm font-medium rounded transition-colors shadow-sm disabled:opacity-70 cursor-pointer"
            >
              {submitting ? (
                <>
                  <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                  Authenticating...
                </>
              ) : (
                <>
                  {isRegister ? "Create Account & Enter" : "Access Workspace"}
                  <ArrowRight className="w-4 h-4 ml-2" />
                </>
              )}
            </button>
          </form>

          <div className="mt-6 pt-4 border-t border-[#D9DEE7] flex items-center justify-center text-xs text-[#57657E] font-mono">
            <ShieldCheck className="w-3.5 h-3.5 mr-1.5 text-[#0F766E]" />
            Encrypted Session • JWT Tokenized
          </div>
        </div>
      </div>
    </div>
  );
}
