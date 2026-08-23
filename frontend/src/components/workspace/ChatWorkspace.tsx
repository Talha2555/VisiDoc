"use client";

import React, { useState, useEffect, useRef } from "react";
import {
  Sparkles,
  User,
  ArrowUp,
  AlertCircle,
  RotateCw,
  BookOpen,
  Clock,
  ShieldCheck,
  ChevronRight,
} from "lucide-react";
import { api, ChatMessage, DocumentItem, DocumentStatusResponse } from "@/lib/api";
import { ActiveCitation } from "@/components/shell/SourceViewerPanel";

interface ChatWorkspaceProps {
  document: DocumentItem;
  onSelectCitation: (citation: ActiveCitation) => void;
  activeCitation: ActiveCitation | null;
}

export function ChatWorkspace({
  document,
  onSelectCitation,
  activeCitation,
}: ChatWorkspaceProps) {
  const [docDetails, setDocDetails] = useState<DocumentStatusResponse | null>(null);
  const [loadingDetails, setLoadingDetails] = useState(true);
  const [detailsError, setDetailsError] = useState<string | null>(null);

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputValue, setInputValue] = useState("");
  const [isSending, setIsSending] = useState(false);

  const chatContainerRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const bottomAnchorRef = useRef<HTMLDivElement>(null);

  // Fetch full status, cached suggested queries, and chat history when active document changes
  useEffect(() => {
    let isMounted = true;
    setMessages([]);
    setLoadingDetails(true);
    setDetailsError(null);

    const fetchDetailsAndHistory = async () => {
      try {
        const [statusData, historyData] = await Promise.all([
          api.getDocumentStatus(document.id),
          api.getChatHistory(document.id).catch((err) => {
            console.warn("Failed to load chat history:", err);
            return [] as ChatMessage[];
          }),
        ]);

        if (isMounted) {
          setDocDetails(statusData);
          if (historyData && historyData.length > 0) {
            setMessages(historyData);
            // If there's a recent AI message with valid citations and no citation selected yet, open first citation
            const lastAiMsgWithCits = [...historyData]
              .reverse()
              .find((m) => m.role === "ai" && m.citations && m.citations.some((c) => c && c.trim().length > 0));
            if (lastAiMsgWithCits && lastAiMsgWithCits.citations) {
              const validCit = lastAiMsgWithCits.citations.find((c) => c && c.trim().length > 0);
              if (validCit) {
                const isTimestamp = validCit.includes(":");
                onSelectCitation({
                  label: isTimestamp ? `Timestamp ${validCit}` : `Page ${validCit}`,
                  contextText: `Referenced content from citation [${validCit}].`,
                  pageNumber: !isTimestamp ? validCit : undefined,
                  timestamp: isTimestamp ? validCit : undefined,
                  messageId: lastAiMsgWithCits.id,
                });
              }
            }
          }

          if (statusData.status !== "ready") {
            setDetailsError(
              `Document is currently ${statusData.status}. Chat is available once status reaches Ready.`
            );
          }
        }
      } catch (err: unknown) {
        if (isMounted) {
          const msg = err instanceof Error ? err.message : "Failed to load document status";
          setDetailsError(msg);
        }
      } finally {
        if (isMounted) setLoadingDetails(false);
      }
    };

    fetchDetailsAndHistory();
    return () => {
      isMounted = false;
    };
  }, [document.id]);

  // Scroll to bottom on new messages
  useEffect(() => {
    if (bottomAnchorRef.current) {
      bottomAnchorRef.current.scrollIntoView({ behavior: "smooth", block: "end" });
    } else if (chatContainerRef.current) {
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

  const handleCitationClick = (
    citation: string,
    messageId: string,
    retrievedContexts?: string[]
  ) => {
    if (!citation || !citation.trim()) return;
    const contexts = (retrievedContexts || []).filter((c) => c && c.trim().length > 0);
    const contextText =
      contexts.length > 0
        ? contexts[0]
        : `Referenced content from citation [${citation}].`;

    const isTimestamp = citation.includes(":");
    onSelectCitation({
      label: isTimestamp ? `Timestamp ${citation}` : `Page ${citation}`,
      contextText,
      pageNumber: !isTimestamp ? citation : undefined,
      timestamp: isTimestamp ? citation : undefined,
      messageId,
    });
  };

  const handleSendMessage = async (queryToSend?: string) => {
    const query = (queryToSend || inputValue).trim();
    if (!query || isSending || document.status !== "ready") return;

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
      const response = await api.sendMessage(document.id, query);

      const validCitations = (response.citations || []).filter((c) => c && c.trim().length > 0);

      const aiMessageId = `ai-${Date.now()}`;
      const newAiMsg: ChatMessage = {
        id: aiMessageId,
        role: "ai",
        content: response.answer,
        citations: validCitations,
        retrieved_contexts: response.retrieved_contexts || [],
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      };

      setMessages((prev) => [...prev, newAiMsg]);

      // Automatically select first citation ONLY if valid citations are present
      if (validCitations.length > 0) {
        handleCitationClick(
          validCitations[0],
          aiMessageId,
          response.retrieved_contexts
        );
      }
    } catch (err: unknown) {
      const errMsg = err instanceof Error ? err.message : "Failed to generate answer from document.";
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

  const fallbackPromptStarters = [
    "What is the primary methodology or architecture presented?",
    "What are the main findings or empirical evaluation results?",
    "What are the key conclusions or limitations discussed?",
  ];

  const promptStarters =
    docDetails?.suggested_queries && docDetails.suggested_queries.length > 0
      ? docDetails.suggested_queries
      : fallbackPromptStarters;

  return (
    <section className="flex-1 flex flex-col h-full bg-cotton max-w-container-max mx-auto w-full relative">
      {/* Warning Banner if Not Ready */}
      {detailsError && (
        <div className="bg-amber-50 border-b border-amber-200 px-6 py-2.5 flex items-center justify-between text-xs text-amber-900 z-10">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 text-amber-600 shrink-0" />
            <span>{detailsError}</span>
          </div>
        </div>
      )}

      {/* Scrollable Conversation Feed */}
      <div
        ref={chatContainerRef}
        className="flex-1 overflow-y-auto px-4 md:px-8 py-6 md:py-10 scroll-smooth pb-36"
      >
        <div className="max-w-[760px] mx-auto flex flex-col gap-8">
          {/* Session Banner */}
          <div className="border-b border-fog pb-5 text-center">
            <p className="font-mono text-xs text-ink-muted">
              Research session active. Multi-vector index engaged for{" "}
              <span className="font-semibold text-ink">{document.filename}</span>.
            </p>
          </div>

          {/* Empty State Prompt Starters */}
          {messages.length === 0 && (
            <div className="py-8 flex flex-col items-center text-center gap-6 animate-in fade-in duration-150">
              <div className="w-12 h-12 rounded-full bg-lens-teal-light border border-lens-teal/20 flex items-center justify-center text-lens-teal shadow-xs">
                <Sparkles className="w-6 h-6" />
              </div>
              <div>
                <h2 className="font-serif text-xl md:text-2xl font-semibold text-ink">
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
                {loadingDetails ? (
                  <div className="space-y-2 w-full">
                    <div className="h-11 bg-cotton rounded border border-fog/60 animate-pulse" />
                    <div className="h-11 bg-cotton rounded border border-fog/60 animate-pulse" />
                    <div className="h-11 bg-cotton rounded border border-fog/60 animate-pulse" />
                  </div>
                ) : (
                  promptStarters.map((starter, idx) => (
                    <button
                      key={idx}
                      onClick={() => handleSendMessage(starter)}
                      disabled={document.status !== "ready" || isSending}
                      className="text-left font-sans text-xs text-ink p-3 bg-white border border-fog rounded-sm hover:border-lens-teal hover:bg-cotton-subtle transition-all active:scale-[0.99] flex items-center justify-between group disabled:opacity-50 disabled:cursor-not-allowed shadow-2xs cursor-pointer"
                    >
                      <span className="leading-snug pr-2">{starter}</span>
                      <ChevronRight className="w-3.5 h-3.5 text-ink-faint group-hover:text-lens-teal group-hover:translate-x-0.5 transition-all shrink-0" />
                    </button>
                  ))
                )}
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
                                handleCitationClick(cit, msg.id, msg.retrieved_contexts)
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
          {/* Bottom Spacer Anchor to ensure the last response line and citations are never overlapped by the sticky input bar */}
          <div ref={bottomAnchorRef} className="h-44 md:h-48 shrink-0" aria-hidden="true" />
        </div>
      </div>

      {/* Sticky Bottom Input Bar */}
      <div className="w-full bg-gradient-to-t from-cotton via-cotton/95 to-transparent pt-6 pb-5 px-4 md:px-8 absolute bottom-0 left-0 z-10 pointer-events-none">
        <div className="max-w-[760px] mx-auto bg-white border border-fog rounded-sm shadow-sm focus-within:border-lens-teal focus-within:ring-1 focus-within:ring-lens-teal transition-all pointer-events-auto">
          {/* Grounded Badge Header */}
          <div className="flex items-center justify-between px-3.5 py-1.5 border-b border-fog bg-[#FAFAFA]">
            <div className="flex items-center gap-1.5 text-lens-teal">
              <ShieldCheck className="w-3.5 h-3.5" />
              <span className="font-mono text-[10px] uppercase tracking-widest text-ink-muted font-medium">
                Multi-Vector Grounded Engine
              </span>
            </div>
            <span className="font-mono text-[10px] text-ink-faint truncate max-w-[240px]">
              {document.filename}
            </span>
          </div>

          {/* Textarea Input and Send Action */}
          <div className="relative flex items-end p-2.5">
            <textarea
              ref={textareaRef}
              value={inputValue}
              onChange={handleTextareaInput}
              onKeyDown={handleKeyDown}
              disabled={document.status !== "ready" || isSending}
              placeholder={
                document.status !== "ready"
                  ? "Document is not ready for chat yet..."
                  : "Ask a question about this document (Enter to send, Shift+Enter for new line)..."
              }
              rows={1}
              className="w-full bg-transparent border-none focus:outline-none resize-none font-sans text-sm text-ink placeholder:text-ink-faint py-1.5 pl-2 pr-12 max-h-[140px] disabled:opacity-50 disabled:cursor-not-allowed"
            />

            <button
              onClick={() => handleSendMessage()}
              disabled={!inputValue.trim() || isSending || document.status !== "ready"}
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
  );
}
