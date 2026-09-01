"use client";

import React, { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import {
  Sparkles,
  User,
  BookOpen,
  Clock,
  FileText,
  Volume2,
  Video,
  ShieldCheck,
  AlertCircle,
  Loader2,
  ExternalLink,
  Copy,
  Check,
} from "lucide-react";
import { api, SharedConversationData } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { MarkdownRenderer } from "@/components/workspace/MarkdownRenderer";

/** Concept 2: The Archival V Brand Logo Mark */
function ArchivalVLogo({ className = "w-7 h-7" }: { className?: string }) {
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

function getModalityIcon(modality?: string) {
  if (modality === "audio") return <Volume2 className="w-3.5 h-3.5 text-purple-600" />;
  if (modality === "video") return <Video className="w-3.5 h-3.5 text-amber-600" />;
  return <FileText className="w-3.5 h-3.5 text-blue-600" />;
}

export default function SharedConversationPage() {
  const params = useParams();
  const router = useRouter();
  const token = params?.token as string;
  const { user, loading: authLoading } = useAuth();

  const [data, setData] = useState<SharedConversationData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [copiedLink, setCopiedLink] = useState(false);

  // Authentication check: redirect to /login if unauthenticated
  useEffect(() => {
    if (!authLoading && !user) {
      router.push(`/login?redirect=/share/${token}`);
    }
  }, [user, authLoading, router, token]);

  useEffect(() => {
    if (!token || authLoading || !user) return;

    let isMounted = true;
    setLoading(true);
    setError(null);

    api
      .getSharedConversation(token)
      .then((res) => {
        if (isMounted) {
          setData(res);
          setLoading(false);
        }
      })
      .catch((err: unknown) => {
        if (isMounted) {
          const msg = err instanceof Error ? err.message : "Failed to load shared conversation.";
          setError(msg);
          setLoading(false);
        }
      });

    return () => {
      isMounted = false;
    };
  }, [token, user, authLoading]);

  const handleCopyShareLink = () => {
    if (typeof window !== "undefined") {
      navigator.clipboard.writeText(window.location.href);
      setCopiedLink(true);
      setTimeout(() => setCopiedLink(false), 2000);
    }
  };

  if (authLoading || (loading && !error && user)) {
    return (
      <div className="min-h-screen bg-cotton flex items-center justify-center font-sans text-ink">
        <div className="flex flex-col items-center gap-3">
          <Loader2 className="w-8 h-8 text-lens-teal animate-spin" />
          <span className="font-mono text-xs text-ink-muted uppercase tracking-wider">
            {authLoading ? "Verifying authentication..." : "Loading snapshot..."}
          </span>
        </div>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="min-h-screen bg-cotton flex items-center justify-center p-4 font-sans text-ink">
        <div className="max-w-md w-full p-6 bg-white border border-fog rounded-md shadow-lg text-center flex flex-col items-center gap-4">
          <div className="w-12 h-12 rounded-full bg-red-50 border border-red-200 flex items-center justify-center text-status-failed">
            <AlertCircle className="w-6 h-6" />
          </div>
          <div>
            <h1 className="font-serif text-lg font-bold text-ink mb-1">
              Conversation Snapshot Unavailable
            </h1>
            <p className="text-xs text-ink-muted leading-relaxed">
              {error || "This shared conversation snapshot is invalid, expired, or access is restricted."}
            </p>
          </div>
          <Link
            href="/"
            className="mt-2 inline-flex items-center gap-1.5 px-4 py-2 bg-lens-teal hover:bg-lens-teal-dark text-white rounded text-xs font-medium transition-all shadow-xs"
          >
            <span>Return to VisiDoc Workspace</span>
          </Link>
        </div>
      </div>
    );
  }

  const isComparison = data.documents.length > 1;

  return (
    <div className="min-h-screen flex flex-col font-sans bg-cotton text-ink">
      {/* 1. Top Archival Navigation Bar */}
      <header className="h-14 border-b border-fog bg-white flex items-center justify-between px-3 sm:px-6 shrink-0 z-30 shadow-xs">
        <div className="flex items-center gap-2.5 min-w-0">
          <Link href="/" className="flex items-center gap-2 group shrink-0">
            <ArchivalVLogo className="w-6 h-6 sm:w-7 sm:h-7 shadow-xs group-hover:scale-105 transition-transform" />
            <span className="font-serif font-bold text-base text-ink tracking-tight group-hover:text-lens-teal transition-colors">
              VisiDoc
            </span>
          </Link>

          {/* Document metadata pill */}
          <div className="flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-cotton-subtle border border-fog text-xs font-mono max-w-[180px] sm:max-w-xs md:max-w-md truncate">
            {isComparison ? (
              <span className="truncate text-citation-gold font-semibold">
                {data.documents.map((d) => d.filename).join(" vs ")}
              </span>
            ) : (
              <>
                {getModalityIcon(data.documents[0]?.modality)}
                <span className="truncate font-medium text-ink">
                  {data.documents[0]?.filename || "Document"}
                </span>
              </>
            )}
          </div>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <button
            onClick={handleCopyShareLink}
            className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-white hover:bg-cotton border border-fog text-xs font-mono text-ink transition-all cursor-pointer shadow-2xs active:scale-95"
            title="Copy link to this shared snapshot"
          >
            {copiedLink ? (
              <>
                <Check className="w-3.5 h-3.5 text-status-ready" />
                <span className="text-status-ready font-semibold">Copied</span>
              </>
            ) : (
              <>
                <Copy className="w-3.5 h-3.5 text-lens-teal" />
                <span>Copy Link</span>
              </>
            )}
          </button>

          <Link
            href="/"
            className="inline-flex items-center gap-1 px-3 py-1 bg-lens-teal hover:bg-lens-teal-dark text-white rounded text-xs font-medium transition-all shadow-xs active:scale-95"
          >
            <span>Workspace</span>
            <ExternalLink className="w-3 h-3 ml-0.5" />
          </Link>
        </div>
      </header>

      {/* 2. Read-Only Static Snapshot Notice Banner */}
      <div className="bg-[#FAF4EB] border-b border-[#FDE68A] px-4 sm:px-6 py-2 flex items-center justify-between text-xs text-[#92400E]">
        <div className="max-w-[760px] mx-auto w-full flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-[#B45309] shrink-0" />
            <span className="font-mono text-[11px]">
              <span className="font-bold uppercase tracking-wider">Shared Read-Only Snapshot</span>
              <span className="hidden sm:inline"> — Frozen transcript with static grounded citations.</span>
            </span>
          </div>
          {data.created_at && (
            <span className="font-mono text-[10px] text-[#B45309]/80 shrink-0">
              {new Date(data.created_at).toLocaleDateString()}
            </span>
          )}
        </div>
      </div>

      {/* 3. Conversation Message Stream */}
      <main className="flex-1 overflow-y-auto px-3 sm:px-6 md:px-8 py-6 md:py-10">
        <div className="max-w-[760px] mx-auto flex flex-col gap-6 md:gap-8">
          {/* Header Banner */}
          <div className="border-b border-fog pb-5 text-center flex flex-col items-center gap-1.5">
            <p className="font-mono text-xs text-ink-muted">
              {isComparison ? (
                <>
                  Snapshot comparison across{" "}
                  <span className="font-semibold text-ink">
                    {data.documents.map((d) => d.filename).join(" & ")}
                  </span>
                </>
              ) : (
                <>
                  Snapshot conversation for{" "}
                  <span className="font-semibold text-ink">
                    {data.documents[0]?.filename}
                  </span>
                </>
              )}
            </p>
          </div>

          {/* Messages */}
          {data.messages.length === 0 ? (
            <div className="py-12 text-center font-mono text-xs text-ink-muted">
              No conversation history in this snapshot.
            </div>
          ) : (
            data.messages.map((msg) => (
              <div key={msg.id} className="flex flex-col gap-4">
                {msg.role === "user" ? (
                  /* User Query */
                  <div className="flex gap-3 md:gap-4 items-start">
                    <div className="w-8 h-8 rounded-full bg-white border border-fog flex items-center justify-center shrink-0 shadow-xs">
                      <User className="w-4 h-4 text-ink" />
                    </div>
                    <div className="pt-0.5 flex-1">
                      <div className="flex items-center gap-2 mb-1">
                        <span className="font-mono text-[10px] uppercase font-semibold text-ink-muted">
                          Researcher
                        </span>
                        {msg.timestamp && (
                          <span className="font-mono text-[10px] text-ink-faint">
                            {msg.timestamp}
                          </span>
                        )}
                      </div>
                      <p className="font-serif text-base md:text-lg text-ink font-medium leading-snug">
                        {msg.content}
                      </p>
                    </div>
                  </div>
                ) : (
                  /* AI Answer */
                  <div className="flex gap-3 md:gap-4 items-start pl-3 md:pl-10">
                    <div className="w-8 h-8 rounded-full bg-lens-teal-light border border-lens-teal/20 flex items-center justify-center shrink-0 text-lens-teal shadow-xs mt-0.5">
                      <Sparkles className="w-4 h-4" />
                    </div>
                    <div className="flex-1 flex flex-col gap-3">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-[10px] uppercase font-semibold text-lens-teal tracking-wider">
                          VisiDoc AI
                        </span>
                        {msg.timestamp && (
                          <span className="font-mono text-[10px] text-ink-faint">
                            {msg.timestamp}
                          </span>
                        )}
                      </div>

                      {/* Rendered Markdown Body */}
                      <MarkdownRenderer
                        content={msg.content}
                        className="text-sm md:text-base text-ink leading-relaxed"
                      />

                      {/* Static Grounded Citation Badges - Non-interactive span elements */}
                      {msg.citations && msg.citations.length > 0 && (
                        <div className="flex flex-wrap items-center gap-2 pt-1">
                          <span className="font-mono text-[10px] uppercase tracking-widest text-ink-faint mr-1 select-none">
                            Sources:
                          </span>
                          {msg.citations.map((cit, idx) => {
                            const isTimestamp = cit.includes(":");
                            return (
                              <span
                                key={idx}
                                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-sm border border-lens-teal/30 bg-lens-teal-light/70 text-lens-teal font-mono text-xs font-semibold select-none cursor-default"
                                title={`Referenced source citation ${cit}`}
                              >
                                {isTimestamp ? (
                                  <Clock className="w-3 h-3 shrink-0 opacity-80" />
                                ) : (
                                  <BookOpen className="w-3 h-3 shrink-0 opacity-80" />
                                )}
                                <span>[{cit}]</span>
                              </span>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  </div>
                )}

                <div className="h-px w-12 bg-fog mx-auto my-2 opacity-60" />
              </div>
            ))
          )}

          {/* Bottom Footer Call to Action */}
          <div className="mt-8 p-6 bg-white border border-fog rounded-md text-center flex flex-col items-center gap-3 shadow-xs">
            <ArchivalVLogo className="w-8 h-8" />
            <div>
              <h3 className="font-serif text-base font-semibold text-ink">
                Analyze Multimodal Documents with VisiDoc
              </h3>
              <p className="font-sans text-xs text-ink-muted mt-1 max-w-sm">
                Ask questions across PDFs, audio recordings, and videos with verifiable citations and multi-vector search.
              </p>
            </div>
            <Link
              href="/"
              className="inline-flex items-center gap-1.5 px-4 py-2 bg-lens-teal hover:bg-lens-teal-dark text-white rounded text-xs font-medium transition-all shadow-xs"
            >
              <span>Go to VisiDoc Workspace</span>
              <ExternalLink className="w-3.5 h-3.5" />
            </Link>
          </div>
        </div>
      </main>
    </div>
  );
}
