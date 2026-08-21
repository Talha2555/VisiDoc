"use client";

import React, { useState, useEffect, useRef } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { useAuth } from "@/lib/auth-context";
import { api, ChatMessage, DocumentStatusResponse } from "@/lib/api";
import {
  ArrowLeft,
  Sparkles,
  User,
  FileText,
  FileAudio,
  FileVideo,
  ArrowUp,
  ExternalLink,
  X,
  Maximize2,
  ShieldCheck,
  AlertCircle,
  RotateCw,
  BookOpen,
  Quote,
  Copy,
  Check,
  Layers,
  ChevronRight,
  Clock
} from "lucide-react";

interface ActiveCitation {
  label: string;
  contextText: string;
  pageNumber?: string;
  timestamp?: string;
  chunkIndex?: number;
  messageId: string;
}

export default function ChatPage() {
  const params = useParams();
  const router = useRouter();
  const { user, loading: authLoading } = useAuth();
  
  const documentId = typeof params?.document_id === "string" 
    ? params.document_id 
    : Array.isArray(params?.document_id) 
      ? params.document_id[0] 
      : "";

  const [documentInfo, setDocumentInfo] = useState<DocumentStatusResponse | null>(null);
  const [docLoading, setDocLoading] = useState(true);
  const [docError, setDocError] = useState<string | null>(null);

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputValue, setInputValue] = useState("");
  const [isSending, setIsSending] = useState(false);

  // Source Viewer State
  const [activeCitation, setActiveCitation] = useState<ActiveCitation | null>(null);
  const [isSourceViewerOpen, setIsSourceViewerOpen] = useState(false);
  const [isExpandedModal, setIsExpandedModal] = useState(false);
  const [copiedContext, setCopiedContext] = useState(false);

  const chatContainerRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Auto-open Source Viewer on large screens (>=1024px) only
  useEffect(() => {
    if (typeof window !== "undefined" && window.innerWidth >= 1024) {
      setIsSourceViewerOpen(true);
    }
  }, []);

  // Auth Protection
  useEffect(() => {
    if (!authLoading && !user) {
      router.replace("/login");
    }
  }, [authLoading, user, router]);


  // Fetch Document Info
  useEffect(() => {
    if (!documentId || !user) return;

    let isMounted = true;
    const fetchDoc = async () => {
      try {
        setDocLoading(true);
        setDocError(null);
        const data = await api.getDocumentStatus(documentId);
        if (isMounted) {
          setDocumentInfo(data);
          if (data.status !== "ready") {
            setDocError(`Document is currently ${data.status}. Chat is only available when status is Ready.`);
          }
        }
      } catch (err: unknown) {
        if (isMounted) {
          const message = err instanceof Error ? err.message : "Failed to load document";
          setDocError(message);
        }
      } finally {
        if (isMounted) setDocLoading(false);
      }
    };

    fetchDoc();
    return () => {
      isMounted = false;
    };
  }, [documentId, user]);

  // Scroll to bottom on new messages
  useEffect(() => {
    if (chatContainerRef.current) {
      chatContainerRef.current.scrollTop = chatContainerRef.current.scrollHeight;
    }
  }, [messages, isSending]);

  // Auto-resize textarea
  const handleTextareaInput = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setInputValue(e.target.value);
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 140)}px`;
    }
  };

  // Helper to get doc icon
  const getDocIcon = (filename?: string) => {
    if (!filename) return <FileText className="w-4 h-4 text-lens-teal" />;
    const lower = filename.toLowerCase();
    if (lower.endsWith(".mp4")) return <FileVideo className="w-4 h-4 text-lens-teal" />;
    if (lower.endsWith(".mp3") || lower.endsWith(".wav")) return <FileAudio className="w-4 h-4 text-lens-teal" />;
    return <FileText className="w-4 h-4 text-lens-teal" />;
  };

  // Select citation & open source viewer
  const handleSelectCitation = (
    citation: string,
    messageId: string,
    retrievedContexts?: string[]
  ) => {
    const contexts = retrievedContexts || [];
    const contextText = contexts.length > 0 ? contexts[0] : `Referenced content from citation [${citation}].`;

    const isTimestamp = citation.includes(":");
    setActiveCitation({
      label: isTimestamp ? `Timestamp ${citation}` : `Page ${citation}`,
      contextText,
      pageNumber: !isTimestamp ? citation : undefined,
      timestamp: isTimestamp ? citation : undefined,
      messageId,
    });
    setIsSourceViewerOpen(true);
  };

  // Send Message Handler
  const handleSendMessage = async (queryToSend?: string) => {
    const query = (queryToSend || inputValue).trim();
    if (!query || isSending || !documentId) return;

    setInputValue("");
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
    }

    const userMessageId = `user-${Date.now()}`;
    const newUserMsg: ChatMessage = {
      id: userMessageId,
      role: "user",
      content: query,
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    };

    setMessages((prev) => [...prev, newUserMsg]);
    setIsSending(true);

    try {
      const response = await api.sendMessage(documentId, query);

      const aiMessageId = `ai-${Date.now()}`;
      const newAiMsg: ChatMessage = {
        id: aiMessageId,
        role: "ai",
        content: response.answer,
        citations: response.citations || [],
        retrieved_contexts: response.retrieved_contexts || [],
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      };

      setMessages((prev) => [...prev, newAiMsg]);

      // Automatically populate active citation if available
      if (response.citations && response.citations.length > 0) {
        handleSelectCitation(
          response.citations[0],
          aiMessageId,
          response.retrieved_contexts
        );
      }
    } catch (err: unknown) {
      const errMsg = err instanceof Error ? err.message : "Failed to generate answer from document.";

      // Add actionable error bubble into conversation
      const errorMsgId = `err-${Date.now()}`;
      const newErrorMsg: ChatMessage = {
        id: errorMsgId,
        role: "ai",
        content: errMsg,
        isError: true,
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      };
      setMessages((prev) => [...prev, newErrorMsg]);
    } finally {
      setIsSending(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  };

  const handleCopyExcerpt = () => {
    if (!activeCitation?.contextText) return;
    navigator.clipboard.writeText(activeCitation.contextText);
    setCopiedContext(true);
    setTimeout(() => setCopiedContext(false), 2000);
  };

  const fallbackPromptStarters = [
    "What is the primary architecture or methodology presented?",
    "What are the main findings or empirical evaluation results?",
    "What are the key conclusions or limitations discussed?",
  ];

  const promptStarters =
    documentInfo?.suggested_queries && documentInfo.suggested_queries.length > 0
      ? documentInfo.suggested_queries
      : fallbackPromptStarters;


  if (authLoading || (docLoading && !documentInfo)) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center min-h-screen bg-cotton p-6">
        <div className="flex items-center gap-3 text-ink-muted">
          <RotateCw className="w-5 h-5 animate-spin text-lens-teal" />
          <span className="font-mono text-sm">Initializing research session...</span>
        </div>
      </div>
    );
  }

  return (
    <div className="h-screen flex flex-col font-sans bg-cotton text-ink overflow-hidden selection:bg-lens-teal selection:text-white">
      {/* Top Header / Minimal Navigation */}
      <header className="flex-none h-16 border-b border-fog bg-white flex items-center px-4 md:px-6 justify-between shrink-0 z-10">
        <div className="flex items-center gap-3 md:gap-4 overflow-hidden">
          <Link
            href="/"
            className="flex items-center text-ink hover:text-lens-teal transition-colors group shrink-0"
          >
            <ArrowLeft className="w-4 h-4 mr-1.5 group-hover:-translate-x-0.5 transition-transform" />
            <span className="font-mono text-xs font-semibold uppercase tracking-wider hidden sm:inline">
              Dashboard
            </span>
          </Link>

          <div className="h-5 w-px bg-fog mx-1 shrink-0" />

          <div className="flex items-center gap-2.5 min-w-0">
            {getDocIcon(documentInfo?.filename)}
            <h1 className="font-serif text-sm sm:text-base md:text-lg font-semibold tracking-tight text-ink truncate max-w-[150px] sm:max-w-xs md:max-w-md">
              {documentInfo?.filename || "Document Analysis"}
            </h1>
            {documentInfo?.status && (
              <span
                className={`hidden md:inline-flex archival-pill text-[11px] uppercase tracking-wider ${
                  documentInfo.status === "ready"
                    ? "bg-status-ready-bg text-status-ready"
                    : "bg-status-analyzing-bg text-status-analyzing"
                }`}
              >
                {documentInfo.status}
              </span>
            )}
          </div>
        </div>

        <div className="flex items-center gap-2 md:gap-3">
          <button
            onClick={() => setIsSourceViewerOpen(!isSourceViewerOpen)}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-sm border text-xs font-mono transition-all ${
              isSourceViewerOpen
                ? "border-lens-teal bg-lens-teal-light text-lens-teal font-medium"
                : "border-fog bg-white text-ink-muted hover:text-ink hover:border-fog-dark"
            }`}
            title="Toggle Source Viewer Panel"
          >
            <BookOpen className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">
              {isSourceViewerOpen ? "Hide Sources" : "View Sources"}
            </span>
          </button>

          <Link
            href="/"
            className="p-1.5 text-ink-muted hover:text-ink hover:bg-cotton-subtle rounded-sm transition-colors"
            title="Return to Dashboard"
          >
            <ExternalLink className="w-4 h-4" />
          </Link>
        </div>
      </header>

      {/* Global Document Warning Banner */}
      {docError && (
        <div className="bg-amber-50 border-b border-amber-200 px-6 py-2.5 flex items-center justify-between text-xs text-amber-900 z-10">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 text-amber-600 shrink-0" />
            <span>{docError}</span>
          </div>
          <Link href="/" className="font-mono underline font-medium hover:text-amber-950">
            View status in dashboard
          </Link>
        </div>
      )}

      {/* Main Workspace Area: Split-View */}
      <main className="flex-1 flex overflow-hidden relative">
        {/* Source Viewer Left Panel */}
        {isSourceViewerOpen && (
          <aside className="w-full sm:w-[380px] lg:w-[420px] border-r border-fog bg-white flex flex-col h-full shrink-0 z-30 absolute sm:relative shadow-xl sm:shadow-none transition-all duration-200">

            {/* Source Panel Header */}
            <div className="p-3.5 px-4 border-b border-fog flex justify-between items-center bg-cotton">
              <div className="flex items-center gap-2 overflow-hidden">
                <Layers className="w-4 h-4 text-citation-gold shrink-0" />
                <span className="font-mono text-xs uppercase tracking-widest text-ink font-semibold truncate">
                  {activeCitation?.label || "Source Viewer"}
                </span>
              </div>
              <div className="flex items-center gap-1">
                {activeCitation && (
                  <button
                    onClick={() => setIsExpandedModal(true)}
                    className="p-1 text-ink-muted hover:text-lens-teal transition-colors rounded"
                    title="Expand source view"
                  >
                    <Maximize2 className="w-3.5 h-3.5" />
                  </button>
                )}
                <button
                  onClick={() => setIsSourceViewerOpen(false)}
                  className="p-1 text-ink-muted hover:text-ink transition-colors rounded"
                  title="Close panel"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            </div>

            {/* Source Panel Content */}
            <div className="flex-1 p-4 md:p-5 bg-cotton-subtle overflow-y-auto">
              {activeCitation ? (
                <div className="bg-white border border-fog rounded-sm p-4 md:p-5 shadow-sm flex flex-col gap-4">
                  {/* Metadata Header Badge */}
                  <div className="flex items-center justify-between border-b border-fog pb-3">
                    <div>
                      <h3 className="font-serif text-sm md:text-base font-semibold text-ink">
                        Retrieved Context
                      </h3>
                      <p className="font-mono text-[11px] text-citation-gold uppercase tracking-wider mt-0.5">
                        {activeCitation.pageNumber
                          ? `Page ${activeCitation.pageNumber} Reference`
                          : activeCitation.timestamp
                          ? `Timestamp ${activeCitation.timestamp}`
                          : "Document Chunk"}
                      </p>
                    </div>
                    <button
                      onClick={handleCopyExcerpt}
                      className="flex items-center gap-1 font-mono text-[11px] text-ink-muted hover:text-lens-teal px-2 py-1 bg-cotton rounded border border-fog transition-colors"
                      title="Copy context text"
                    >
                      {copiedContext ? (
                        <>
                          <Check className="w-3 h-3 text-status-ready" />
                          <span>Copied</span>
                        </>
                      ) : (
                        <>
                          <Copy className="w-3 h-3" />
                          <span>Copy</span>
                        </>
                      )}
                    </button>
                  </div>

                  {/* Scholarly Quote Highlight Block */}
                  <div className="bg-citation-gold-light/40 border-l-2 border-citation-gold p-3.5 rounded-r-sm">
                    <div className="flex items-start gap-2">
                      <Quote className="w-4 h-4 text-citation-gold shrink-0 mt-0.5" />
                      <p className="font-serif italic text-sm text-ink leading-relaxed">
                        {activeCitation.contextText.slice(0, 240)}
                        {activeCitation.contextText.length > 240 ? "..." : ""}
                      </p>
                    </div>
                  </div>

                  {/* Complete Chunk Text */}
                  <div className="flex flex-col gap-2">
                    <span className="font-mono text-[10px] text-ink-faint uppercase tracking-wider">
                      Full Retrieved Segment
                    </span>
                    <div className="font-mono text-xs text-ink-muted bg-cotton p-3.5 rounded-sm border border-fog leading-relaxed whitespace-pre-wrap max-h-[320px] overflow-y-auto">
                      {activeCitation.contextText}
                    </div>
                  </div>

                  {/* Bottom Verification Footer */}
                  <div className="pt-2 border-t border-fog flex items-center justify-between text-[11px] font-mono text-ink-faint">
                    <span className="truncate max-w-[200px]">
                      {documentInfo?.filename || "Source Document"}
                    </span>
                    <span className="text-lens-teal flex items-center gap-1">
                      <ShieldCheck className="w-3.5 h-3.5" /> Grounded Chunk
                    </span>
                  </div>
                </div>
              ) : (
                <div className="h-full flex flex-col items-center justify-center text-center p-6 text-ink-muted border border-dashed border-fog rounded-sm bg-white/50">
                  <BookOpen className="w-8 h-8 text-fog-dark mb-3 stroke-[1.5]" />
                  <p className="font-serif text-sm font-semibold text-ink mb-1">
                    No Source Selected
                  </p>
                  <p className="font-sans text-xs text-ink-faint max-w-[220px] leading-relaxed">
                    Click any citation chip (e.g. <span className="font-mono text-citation-gold">[Pg. 5]</span>) in the assistant&apos;s answer to inspect the exact retrieved text.
                  </p>
                </div>
              )}
            </div>
          </aside>
        )}

        {/* Chat Feed & Interaction Center */}
        <section className="flex-1 flex flex-col h-full bg-cotton max-w-container-max mx-auto w-full relative">
          {/* Scrollable Conversation Stream */}
          <div
            ref={chatContainerRef}
            className="flex-1 overflow-y-auto px-4 md:px-8 py-6 md:py-10 scroll-smooth pb-36"
          >
            <div className="max-w-[760px] mx-auto flex flex-col gap-8">
              {/* Intro / Session Banner */}
              <div className="border-b border-fog pb-6 text-center">
                <p className="font-mono text-xs text-ink-muted">
                  Session initialized. Multi-vector retrieval pipeline engaged with{" "}
                  <span className="font-semibold text-ink">
                    {documentInfo?.filename || "document"}
                  </span>
                  .
                </p>
              </div>

              {/* Empty State Prompt Starters */}
              {messages.length === 0 && (
                <div className="py-8 flex flex-col items-center text-center gap-6">
                  <div className="w-12 h-12 rounded-full bg-lens-teal-light border border-lens-teal/20 flex items-center justify-center text-lens-teal">
                    <Sparkles className="w-6 h-6" />
                  </div>
                  <div>
                    <h2 className="font-serif text-xl font-semibold text-ink">
                      Ask a question about this document
                    </h2>
                    <p className="font-sans text-xs text-ink-muted mt-1 max-w-md">
                      Inquire about methodology, key findings, equations, figures, or transcripts. Answers include verifiable citations.
                    </p>
                  </div>

                  <div className="w-full flex flex-col gap-2 max-w-lg mt-2">
                    <span className="font-mono text-[10px] uppercase tracking-widest text-ink-faint text-left">
                      Suggested Questions
                    </span>
                    {promptStarters.map((starter, idx) => (
                      <button
                        key={idx}
                        onClick={() => handleSendMessage(starter)}
                        disabled={documentInfo?.status !== "ready" || isSending}
                        className="text-left font-sans text-xs text-ink p-3 bg-white border border-fog rounded-sm hover:border-lens-teal hover:bg-cotton-subtle transition-all active:scale-[0.99] flex items-center justify-between group disabled:opacity-50 disabled:cursor-not-allowed shadow-2xs cursor-pointer"
                      >
                        <span className="leading-snug pr-2">{starter}</span>
                        <ChevronRight className="w-3.5 h-3.5 text-ink-faint group-hover:text-lens-teal group-hover:translate-x-0.5 transition-all shrink-0" />
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {/* Chat Message List */}
              {messages.map((msg) => (
                <div key={msg.id} className="flex flex-col gap-4">
                  {msg.role === "user" ? (
                    /* User Message */
                    <div className="flex gap-3 md:gap-4 items-start">
                      <div className="w-8 h-8 rounded-full bg-white border border-fog flex items-center justify-center shrink-0 shadow-xs">
                        <User className="w-4 h-4 text-ink" />
                      </div>
                      <div className="pt-0.5 flex-1">
                        <div className="flex items-center gap-2 mb-1">
                          <span className="font-mono text-[10px] uppercase font-semibold text-ink-muted">
                            Researcher
                          </span>
                          <span className="font-mono text-[10px] text-ink-faint">
                            {msg.timestamp}
                          </span>
                        </div>
                        <p className="font-serif text-base md:text-lg text-ink font-medium leading-snug">
                          {msg.content}
                        </p>
                      </div>
                    </div>
                  ) : (
                    /* AI Assistant Message */
                    <div className="flex gap-3 md:gap-4 items-start pl-3 md:pl-10">
                      <div className="w-8 h-8 rounded-full bg-lens-teal-light border border-lens-teal/20 flex items-center justify-center shrink-0 text-lens-teal shadow-xs mt-0.5">
                        <Sparkles className="w-4 h-4" />
                      </div>
                      <div className="flex-1 flex flex-col gap-3">
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-[10px] uppercase font-semibold text-lens-teal tracking-wider">
                            VisiDoc AI
                          </span>
                          <span className="font-mono text-[10px] text-ink-faint">
                            {msg.timestamp}
                          </span>
                        </div>

                        {/* Message Content or Error Card */}
                        {msg.isError ? (
                          <div className="p-3.5 bg-red-50 border border-red-200 rounded-sm text-red-900 text-xs flex flex-col gap-2 shadow-xs">
                            <div className="flex items-start gap-2">
                              <AlertCircle className="w-4 h-4 text-red-600 shrink-0 mt-0.5" />
                              <div className="flex-1">
                                <span className="font-semibold block mb-0.5">Query Failed</span>
                                <span className="leading-relaxed">{msg.content}</span>
                              </div>
                            </div>
                            <div className="pt-2 border-t border-red-200 flex items-center gap-3">
                              <button
                                onClick={() => {
                                  const lastUserMsg = [...messages]
                                    .reverse()
                                    .find((m) => m.role === "user");
                                  if (lastUserMsg) handleSendMessage(lastUserMsg.content);
                                }}
                                className="inline-flex items-center gap-1 font-mono text-[11px] text-red-800 hover:text-red-950 font-semibold underline cursor-pointer"
                              >
                                <RotateCw className="w-3 h-3" /> Retry query
                              </button>
                            </div>
                          </div>
                        ) : (
                          <div className="font-sans text-sm md:text-base text-ink leading-relaxed whitespace-pre-wrap">
                            {msg.content}
                          </div>
                        )}

                        {/* Citation Chips */}
                        {!msg.isError && msg.citations && msg.citations.length > 0 && (
                          <div className="flex flex-wrap items-center gap-2 pt-1">
                            <span className="font-mono text-[10px] uppercase tracking-widest text-ink-faint mr-1">
                              Sources:
                            </span>
                            {msg.citations.map((cit, idx) => {
                              const isActive =
                                activeCitation?.messageId === msg.id &&
                                (activeCitation?.pageNumber === cit || activeCitation?.timestamp === cit);
                              const isTimestamp = cit.includes(":");
                              return (
                                <button
                                  key={idx}
                                  onClick={() =>
                                    handleSelectCitation(cit, msg.id, msg.retrieved_contexts)
                                  }
                                  className={`group flex items-center gap-1.5 px-2.5 py-1 rounded-sm border transition-all active:scale-95 cursor-pointer shadow-2xs ${
                                    isActive
                                      ? "border-citation-gold bg-citation-gold text-white shadow-xs ring-2 ring-lens-teal ring-offset-1"
                                      : "border-citation-gold/60 bg-citation-gold-light text-citation-gold hover:bg-citation-gold hover:text-white"
                                  }`}
                                  title={`Inspect source for ${isTimestamp ? "Timestamp" : "Page"} ${cit}`}
                                >
                                  {isTimestamp ? (
                                    <Clock className="w-3 h-3 shrink-0" />
                                  ) : (
                                    <BookOpen className="w-3 h-3 shrink-0" />
                                  )}
                                  <span className="font-mono text-xs font-semibold tracking-wide">
                                    [{isTimestamp ? cit : `Pg. ${cit}`}]
                                  </span>
                                </button>
                              );
                            })}
                          </div>
                        )}
                      </div>
                    </div>
                  )}

                  {/* Subtle divider between turns */}
                  <div className="h-px w-12 bg-fog mx-auto my-2 opacity-60" />
                </div>
              ))}

              {/* Generating / Thinking Pulse */}
              {isSending && (
                <div className="flex gap-3 md:gap-4 items-start pl-3 md:pl-10">
                  <div className="w-8 h-8 rounded-full bg-lens-teal-light border border-lens-teal/20 flex items-center justify-center shrink-0 text-lens-teal animate-pulse">
                    <Sparkles className="w-4 h-4" />
                  </div>
                  <div className="flex-1 flex flex-col gap-2">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[10px] uppercase font-semibold text-lens-teal tracking-wider">
                        VisiDoc AI
                      </span>
                      <span className="font-mono text-[10px] text-ink-faint">
                        Retrieving & formulating...
                      </span>
                    </div>
                    <div className="flex items-center gap-1.5 p-3 bg-white border border-fog rounded-sm w-fit shadow-xs">
                      <span className="w-2 h-2 rounded-full bg-lens-teal animate-bounce [animation-delay:-0.3s]" />
                      <span className="w-2 h-2 rounded-full bg-lens-teal animate-bounce [animation-delay:-0.15s]" />
                      <span className="w-2 h-2 rounded-full bg-lens-teal animate-bounce" />
                      <span className="font-mono text-xs text-ink-muted ml-2">
                        Querying multi-vector indices...
                      </span>
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Sticky Bottom Input Bar */}
          <div className="w-full bg-gradient-to-t from-cotton via-cotton/95 to-transparent pt-6 pb-5 px-4 md:px-8 absolute bottom-0 left-0 z-10">
            <div className="max-w-[760px] mx-auto bg-white border border-fog rounded-sm shadow-sm focus-within:border-lens-teal focus-within:ring-1 focus-within:ring-lens-teal transition-all">
              {/* Grounded Badge Header */}
              <div className="flex items-center justify-between px-3.5 py-1.5 border-b border-fog bg-[#FAFAFA]">
                <div className="flex items-center gap-1.5 text-lens-teal">
                  <ShieldCheck className="w-3.5 h-3.5" />
                  <span className="font-mono text-[10px] uppercase tracking-widest text-ink-muted font-medium">
                    Multi-Vector Grounded Engine
                  </span>
                </div>
                {documentInfo?.filename && (
                  <span className="font-mono text-[10px] text-ink-faint truncate max-w-[240px]">
                    {documentInfo.filename}
                  </span>
                )}
              </div>

              {/* Textarea Input and Send Action */}
              <div className="relative flex items-end p-2.5">
                <textarea
                  ref={textareaRef}
                  value={inputValue}
                  onChange={handleTextareaInput}
                  onKeyDown={handleKeyDown}
                  disabled={documentInfo?.status !== "ready" || isSending}
                  placeholder={
                    documentInfo?.status !== "ready"
                      ? "Document is not ready for chat yet..."
                      : "Ask a question about this document (Enter to send, Shift+Enter for new line)..."
                  }
                  rows={1}
                  className="w-full bg-transparent border-none focus:outline-none resize-none font-sans text-sm text-ink placeholder:text-ink-faint py-1.5 pl-2 pr-12 max-h-[140px] disabled:opacity-50 disabled:cursor-not-allowed"
                />

                <button
                  onClick={() => handleSendMessage()}
                  disabled={!inputValue.trim() || isSending || documentInfo?.status !== "ready"}
                  className="absolute right-3 bottom-3 w-8 h-8 bg-lens-teal hover:bg-lens-teal-dark disabled:bg-fog disabled:cursor-not-allowed text-white flex items-center justify-center rounded-sm transition-all active:scale-95 shadow-xs cursor-pointer"
                  title="Send query"
                >
                  <ArrowUp className="w-4 h-4" />
                </button>
              </div>
            </div>


            <div className="max-w-[760px] mx-auto text-center mt-2">
              <p className="font-mono text-[10px] uppercase tracking-wider text-ink-faint">
                Responses are synthesized from retrieved context and verifiable via citations.
              </p>
            </div>
          </div>
        </section>
      </main>

      {/* Expanded Modal for Deep Source Inspection */}
      {isExpandedModal && activeCitation && (
        <div className="fixed inset-0 bg-ink/40 backdrop-blur-xs flex items-center justify-center p-4 z-50 animate-in fade-in duration-150">
          <div className="bg-white border border-fog rounded-md max-w-2xl w-full max-h-[85vh] flex flex-col shadow-xl">
            <div className="p-4 border-b border-fog flex justify-between items-center bg-cotton">
              <div className="flex items-center gap-2">
                <Layers className="w-4 h-4 text-citation-gold" />
                <h3 className="font-serif text-base font-semibold text-ink">
                  {activeCitation.label} — Source Excerpt
                </h3>
              </div>
              <button
                onClick={() => setIsExpandedModal(false)}
                className="p-1 text-ink-muted hover:text-ink rounded transition-colors cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="p-6 overflow-y-auto flex flex-col gap-4">
              <div className="bg-citation-gold-light border-l-3 border-citation-gold p-4 rounded-r-sm">
                <p className="font-serif italic text-base text-ink leading-relaxed">
                  &ldquo;{activeCitation.contextText}&rdquo;
                </p>
              </div>

              <div className="flex flex-col gap-1.5 mt-2">
                <span className="font-mono text-xs font-semibold uppercase tracking-wider text-ink-muted">
                  Document Metadata
                </span>
                <div className="bg-cotton p-3 rounded border border-fog font-mono text-xs text-ink-muted flex flex-col gap-1">
                  <div>Document: {documentInfo?.filename}</div>
                  <div>Document ID: {documentId}</div>
                  {activeCitation.pageNumber && <div>Target Page: {activeCitation.pageNumber}</div>}
                  {activeCitation.timestamp && <div>Target Timestamp: {activeCitation.timestamp}</div>}
                </div>
              </div>
            </div>

            <div className="p-4 border-t border-fog bg-cotton flex justify-end">
              <button
                onClick={() => setIsExpandedModal(false)}
                className="px-4 py-1.5 bg-lens-teal text-white font-mono text-xs rounded-sm hover:bg-lens-teal-dark transition-colors cursor-pointer"
              >
                Close Preview
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
