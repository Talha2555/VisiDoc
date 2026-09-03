"use client";

import React, { useState, useEffect, useRef } from "react";
import {
  Sparkles,
  User,
  ArrowUp,
  AlertCircle,
  AlertTriangle,
  RotateCw,
  BookOpen,
  Clock,
  ShieldCheck,
  ChevronRight,
  RefreshCw,
  Share2,
  Check,
  Loader2,
} from "lucide-react";
import { api, ChatMessage, DocumentItem, DocumentStatusResponse } from "@/lib/api";
import { ActiveCitation } from "@/components/shell/SourceViewerPanel";
import { MarkdownRenderer } from "@/components/workspace/MarkdownRenderer";
import { formatUserFacingError } from "@/lib/utils";

interface ChatWorkspaceProps {
  document?: DocumentItem | null;
  comparisonDocuments?: DocumentItem[];
  onSelectCitation: (citation: ActiveCitation, openViewer?: boolean) => void;
  onMessageSent?: () => void;
  activeCitation: ActiveCitation | null;
}

export function ChatWorkspace({
  document,
  comparisonDocuments = [],
  onSelectCitation,
  onMessageSent,
  activeCitation,
}: ChatWorkspaceProps) {
  const isComparison = comparisonDocuments.length > 1;
  const primaryDoc = document || (comparisonDocuments.length > 0 ? comparisonDocuments[0] : null);
  const activeDocIds = isComparison
    ? comparisonDocuments.map((d) => d.id)
    : primaryDoc
    ? [primaryDoc.id]
    : [];

  const [docDetails, setDocDetails] = useState<DocumentStatusResponse | null>(null);
  const [multiDocDetails, setMultiDocDetails] = useState<DocumentStatusResponse[]>([]);
  const [loadingDetails, setLoadingDetails] = useState(true);
  const [detailsError, setDetailsError] = useState<string | null>(null);
  const [retryingDocId, setRetryingDocId] = useState<string | null>(null);

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputValue, setInputValue] = useState("");
  const [isSending, setIsSending] = useState(false);

  // Share session state
  const [isSharing, setIsSharing] = useState(false);
  const [shareSuccess, setShareSuccess] = useState<string | null>(null);
  const [shareError, setShareError] = useState<string | null>(null);

  const handleShareSession = async () => {
    const sessionId = isComparison
      ? comparisonDocuments.map((d) => d.id).sort().join("+")
      : primaryDoc?.id;
    if (!sessionId || isSharing) return;

    setIsSharing(true);
    setShareError(null);
    setShareSuccess(null);
    try {
      const res = await api.shareConversation(sessionId);
      const fullUrl = `${window.location.origin}${res.share_url}`;
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(fullUrl);
        setShareSuccess("Link copied to clipboard!");
      } else {
        // Fallback
        setShareSuccess(`Shared link created: ${res.share_url}`);
      }
      setTimeout(() => setShareSuccess(null), 3500);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to generate share link";
      setShareError(msg);
      setTimeout(() => setShareError(null), 4000);
    } finally {
      setIsSharing(false);
    }
  };

  const chatContainerRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const bottomAnchorRef = useRef<HTMLDivElement>(null);

  // Helper to extract citation chips from raw text if citations array is empty
  const extractCitationsFromText = (text: string): string[] => {
    if (!text) return [];
    const citRegex = /\[([^\]]+?,\s*(?:pg\.?\s*|page\s*)?\d{1,3})\]|\[([^\]]+?,\s*\d{1,2}:\d{2})\]|\[(?:pg\.?\s*|page\s*)?(\d{1,3})\]|\[(\d{1,2}:\d{2})\]/gi;
    const matches: string[] = [];
    const seen = new Set<string>();
    let match;
    while ((match = citRegex.exec(text)) !== null) {
      const val = match[1] || match[2] || match[3] || match[4];
      if (val && !seen.has(val)) {
        seen.add(val);
        matches.push(val);
      }
    }
    return matches;
  };

  // Fetch full status, cached suggested queries, and chat history when active document(s) change
  useEffect(() => {
    let isMounted = true;
    setMessages([]);
    setLoadingDetails(true);
    setDetailsError(null);

    if (activeDocIds.length === 0) {
      setLoadingDetails(false);
      return;
    }

    const fetchDetailsAndHistory = async () => {
      try {
        if (isComparison) {
          const [statuses, historyData] = await Promise.all([
            Promise.all(comparisonDocuments.map((d) => api.getDocumentStatus(d.id))),
            api.getChatHistory(activeDocIds).catch((err) => {
              console.warn("Failed to load comparison chat history:", err);
              return [] as ChatMessage[];
            }),
          ]);

          if (isMounted) {
            setMultiDocDetails(statuses);
            if (historyData && historyData.length > 0) {
              const normalizedHistory = historyData.map((m) => ({
                ...m,
                citations: m.citations && m.citations.length > 0 ? m.citations : extractCitationsFromText(m.content),
              }));
              setMessages(normalizedHistory);

              const lastAiMsgWithCits = [...normalizedHistory]
                .reverse()
                .find((m) => m.role === "ai" && m.citations && m.citations.length > 0);

              if (lastAiMsgWithCits && lastAiMsgWithCits.citations && lastAiMsgWithCits.citations.length > 0) {
                handleCitationClick(lastAiMsgWithCits.citations[0], lastAiMsgWithCits.id, lastAiMsgWithCits.retrieved_contexts || [], false);
              } else if (comparisonDocuments[0]) {
                // Fallback to Page 1 of first comparison document
                onSelectCitation({
                  label: "Page 1",
                  contextText: "",
                  pageNumber: "1",
                  messageId: "doc-init",
                  documentId: comparisonDocuments[0].id,
                  documentFilename: comparisonDocuments[0].filename,
                  docModality: comparisonDocuments[0].modality,
                }, false);
              }
            } else if (comparisonDocuments[0]) {
              // Empty history - default to Page 1 of first comparison doc
              onSelectCitation({
                label: "Page 1",
                contextText: "",
                pageNumber: "1",
                messageId: "doc-init",
                documentId: comparisonDocuments[0].id,
                documentFilename: comparisonDocuments[0].filename,
                docModality: comparisonDocuments[0].modality,
              }, false);
            }

            const unready = statuses.filter((s) => s.status !== "ready" && s.status !== "partial");
            if (unready.length > 0) {
              setDetailsError(
                `One or more selected documents are still processing or failed (${unready.map((u) => u.filename).join(", ")}).`
              );
            }
          }
        } else if (primaryDoc) {
          const [statusData, historyData] = await Promise.all([
            api.getDocumentStatus(primaryDoc.id),
            api.getChatHistory(primaryDoc.id).catch((err) => {
              console.warn("Failed to load chat history:", err);
              return [] as ChatMessage[];
            }),
          ]);

          if (isMounted) {
            setDocDetails(statusData);
            if (historyData && historyData.length > 0) {
              const normalizedHistory = historyData.map((m) => ({
                ...m,
                citations: m.citations && m.citations.length > 0 ? m.citations : extractCitationsFromText(m.content),
              }));
              setMessages(normalizedHistory);

              const lastAiMsgWithCits = [...normalizedHistory]
                .reverse()
                .find((m) => m.role === "ai" && m.citations && m.citations.length > 0);

              if (lastAiMsgWithCits && lastAiMsgWithCits.citations && lastAiMsgWithCits.citations.length > 0) {
                handleCitationClick(lastAiMsgWithCits.citations[0], lastAiMsgWithCits.id, lastAiMsgWithCits.retrieved_contexts || [], false);
              } else {
                // Fallback to Page 1 of primary doc
                onSelectCitation({
                  label: "Page 1",
                  contextText: "",
                  pageNumber: "1",
                  messageId: "doc-init",
                  documentId: primaryDoc.id,
                  documentFilename: primaryDoc.filename,
                  docModality: primaryDoc.modality,
                }, false);
              }
            } else {
              // Empty history - default to Page 1 of primary doc
              onSelectCitation({
                label: "Page 1",
                contextText: "",
                pageNumber: "1",
                messageId: "doc-init",
                documentId: primaryDoc.id,
                documentFilename: primaryDoc.filename,
                docModality: primaryDoc.modality,
              }, false);
            }

            if (statusData.status !== "ready" && statusData.status !== "partial") {
              setDetailsError(
                `Document is currently ${statusData.status}. Chat is available once status reaches Ready or Partial.`
              );
            }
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
  }, [JSON.stringify(activeDocIds)]);

  const handleRetryDocument = async (docId: string) => {
    setRetryingDocId(docId);
    try {
      await api.retryDocumentProcessing(docId);
      setTimeout(async () => {
        if (isComparison) {
          const updated = await Promise.all(comparisonDocuments.map((d) => api.getDocumentStatus(d.id)));
          setMultiDocDetails(updated);
        } else if (primaryDoc) {
          const updated = await api.getDocumentStatus(primaryDoc.id);
          setDocDetails(updated);
        }
        setRetryingDocId(null);
      }, 1000);
    } catch (err) {
      console.error("Retry failed:", err);
      setRetryingDocId(null);
    }
  };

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
    retrievedContexts?: string[],
    openViewer?: boolean
  ) => {
    if (!citation || !citation.trim()) return;
    const contexts = (retrievedContexts || []).filter((c) => c && c.trim().length > 0);
    const contextText =
      contexts.length > 0
        ? contexts[0]
        : `Referenced content from citation [${citation}].`;

    // Disambiguate document in multi-doc comparison
    let targetDocId = primaryDoc?.id;
    let targetDocFilename = primaryDoc?.filename;
    let targetModality = primaryDoc?.modality;

    // Robust Page number extraction from citation string (e.g. "[12]", "12", "Pg. 12", "Doc, Pg. 12", "Doc, 12")
    const explicitPageMatch = citation.match(/(?:pg\.?|page|pages)\s*(\d+)|\,\s*(?:pg\.?|page)?\s*(\d+)|\[\s*(\d+)\s*\]/i);
    const tsMatch = citation.match(/\b(\d{1,2}:\d{2})\b/);

    let citPageNum: string | null = null;
    if (explicitPageMatch) {
      citPageNum = explicitPageMatch[1] || explicitPageMatch[2] || explicitPageMatch[3];
    } else if (!tsMatch) {
      const digitMatch = citation.match(/\b\d+\b/) || citation.match(/\d+/);
      if (digitMatch) {
        citPageNum = digitMatch[0];
      }
    }
    const citTs = tsMatch ? tsMatch[1] : null;

    const rawCitTitle = citation.split(",")[0].replace(/[\[\]]/g, "").trim();
    const normCitTitle = rawCitTitle.replace(/[_-]/g, " ").toLowerCase();

    if (isComparison) {
      let matched = false;

      // -------------------------------------------------------------
      // PRIMARY METHOD: Structured Context-Assisted Header Resolution
      // Reads the canonical [Source: <filename> | ID: <doc_id> | ...] 
      // embedded directly by the backend retrieval pipeline.
      // -------------------------------------------------------------
      if (contexts.length > 0) {
        const candidateContexts: { hasPageMatch: boolean; hasNameMatch: boolean; ctx: string }[] = [];

        for (const ctx of contexts) {
          const pageMatches = !!citPageNum && (ctx.includes(`Page ${citPageNum}`) || ctx.includes(`Pg. ${citPageNum}`));
          const tsMatches = !!citTs && ctx.includes(`Timestamp ${citTs}`);

          let nameMatches = false;
          const srcHeader = ctx.match(/\[Source:\s*([^|\]]+)/i);
          if (srcHeader && srcHeader[1]) {
            const rawHeaderName = srcHeader[1].trim().toLowerCase();
            const headerStem = rawHeaderName.replace(/\.[^/.]+$/, "");
            const headerNorm = headerStem.replace(/[_-]/g, " ");

            if (headerNorm === normCitTitle || headerStem === rawCitTitle.toLowerCase()) {
              nameMatches = true;
            } else {
              const boundaryRegex = new RegExp(`(^|[^a-z0-9])${headerNorm.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}([^a-z0-9]|$)`, "i");
              if (boundaryRegex.test(normCitTitle)) {
                nameMatches = true;
              }
            }
          }

          if ((pageMatches && nameMatches) || nameMatches || (pageMatches && !citTs)) {
            candidateContexts.push({ hasPageMatch: pageMatches, hasNameMatch: nameMatches, ctx });
          }
        }

        // Sort candidate contexts so contexts matching both name and page/timestamp are evaluated first
        candidateContexts.sort((a, b) => {
          if (a.hasPageMatch && a.hasNameMatch && (!b.hasPageMatch || !b.hasNameMatch)) return -1;
          if (b.hasPageMatch && b.hasNameMatch && (!a.hasPageMatch || !a.hasNameMatch)) return 1;
          if (a.hasNameMatch && !b.hasNameMatch) return -1;
          if (b.hasNameMatch && !a.hasNameMatch) return 1;
          return 0;
        });

        const searchPool = candidateContexts.length > 0 ? candidateContexts.map((c) => c.ctx) : contexts;

        for (const ctx of searchPool) {
          // Check for direct Document UUID in context header: [Source: ... | ID: <uuid> ...]
          const idHeaderMatch = ctx.match(/\[Source:[^|\]]+\|\s*ID:\s*([a-f0-9-]+)/i);
          if (idHeaderMatch && idHeaderMatch[1]) {
            const exactDocById = comparisonDocuments.find((d) => d.id === idHeaderMatch[1]);
            if (exactDocById) {
              targetDocId = exactDocById.id;
              targetDocFilename = exactDocById.filename;
              targetModality = exactDocById.modality;
              matched = true;
              break;
            }
          }

          // Check for exact canonical filename in context header: [Source: <filename> | ...]
          const srcHeaderMatch = ctx.match(/\[Source:\s*([^|\]]+)/i);
          if (srcHeaderMatch && srcHeaderMatch[1]) {
            const rawSrcName = srcHeaderMatch[1].trim();
            const exactDocByName = comparisonDocuments.find(
              (d) => d.filename.toLowerCase() === rawSrcName.toLowerCase()
            );
            if (exactDocByName) {
              targetDocId = exactDocByName.id;
              targetDocFilename = exactDocByName.filename;
              targetModality = exactDocByName.modality;
              matched = true;
              break;
            }
          }
        }
      }

      // -------------------------------------------------------------
      // FALLBACK METHOD: Longest-Stem-First Exact Word Boundary Match
      // (Only triggered if structured context headers are unavailable)
      // -------------------------------------------------------------
      if (!matched) {
        const cleanCit = citation.toLowerCase().trim();
        // Sort comparison documents by filename stem length descending to prevent shorter stems (e.g. "Report") 
        // from colliding with longer stems (e.g. "Report_Q2")
        const sortedCompDocs = [...comparisonDocuments].sort((a, b) => {
          const stemA = a.filename.replace(/\.[^/.]+$/, "").length;
          const stemB = b.filename.replace(/\.[^/.]+$/, "").length;
          return stemB - stemA;
        });

        for (const compDoc of sortedCompDocs) {
          const stem = compDoc.filename.replace(/\.[^/.]+$/, "").toLowerCase();
          const normStem = stem.replace(/[_-]/g, " ");
          const normCit = cleanCit.replace(/[_-]/g, " ");

          const regex = new RegExp(`(^|[^a-z0-9])${stem.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}([^a-z0-9]|$)`, "i");
          const normRegex = new RegExp(`(^|[^a-z0-9])${normStem.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}([^a-z0-9]|$)`, "i");

          if (regex.test(cleanCit) || normRegex.test(normCit)) {
            targetDocId = compDoc.id;
            targetDocFilename = compDoc.filename;
            targetModality = compDoc.modality;
            matched = true;
            break;
          }
        }
      }
    }

    const isTimestamp = !!tsMatch;
    const cleanLabel = citation;

    onSelectCitation(
      {
        label: cleanLabel,
        contextText,
        pageNumber: citPageNum || undefined,
        timestamp: tsMatch ? tsMatch[1] : undefined,
        messageId,
        documentId: targetDocId,
        documentFilename: targetDocFilename,
        docModality: targetModality,
      },
      openViewer
    );
  };

  const handleSendMessage = async (queryToSend?: string) => {
    const query = (queryToSend || inputValue).trim();
    if (!query || isSending || detailsError) return;

    if (onMessageSent) {
      onMessageSent();
    }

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
      const response = await api.sendMessage(
        isComparison ? activeDocIds : primaryDoc!.id,
        query
      );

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

      // Automatically select first citation in state without forcing open mobile full-screen overlay
      if (validCitations.length > 0) {
        handleCitationClick(
          validCitations[0],
          aiMessageId,
          response.retrieved_contexts,
          false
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

  // Dynamically generate comparison prompt starters from participating documents' cached suggested queries
  const promptStarters = React.useMemo(() => {
    if (isComparison) {
      const d1 = comparisonDocuments[0];
      const d2 = comparisonDocuments[1];
      const q1 = multiDocDetails[0]?.suggested_queries?.[0];
      const q2 = multiDocDetails[1]?.suggested_queries?.[0];

      return [
        `Compare the primary methodology and architecture between ${d1?.filename} and ${d2?.filename}.`,
        q1 && q2
          ? `How does "${q1}" in ${d1?.filename} contrast with "${q2}" in ${d2?.filename}?`
          : `Compare the key findings and empirical results in ${d1?.filename} vs ${d2?.filename}.`,
        `What are the main advantages, trade-offs, or structural differences between ${d1?.filename} and ${d2?.filename}?`,
      ];
    }
    return docDetails?.suggested_queries && docDetails.suggested_queries.length > 0
      ? docDetails.suggested_queries
      : [
          "What is the primary methodology or architecture presented?",
          "What are the main findings or empirical evaluation results?",
          "What are the key conclusions or limitations discussed?",
        ];
  }, [isComparison, comparisonDocuments, multiDocDetails, docDetails]);

  return (
    <section className="flex-1 flex flex-col h-full bg-cotton max-w-container-max mx-auto w-full relative">
      {/* Warning Banner if Not Ready */}
      {detailsError && (
        <div className="bg-amber-50 border-b border-amber-200 px-4 sm:px-6 py-2.5 flex items-center justify-between text-xs text-amber-900 z-10 shadow-xs">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 text-amber-600 shrink-0" />
            <span>{detailsError}</span>
          </div>
        </div>
      )}

      {/* Partial Ingestion Notice Banner */}
      {!detailsError &&
        (isComparison
          ? multiDocDetails.filter((d) => d.status === "partial")
          : docDetails?.status === "partial"
          ? [docDetails]
          : []
        ).length > 0 && (
          <div className="bg-[#FAF4EB] border-b border-[#FDE68A] px-4 sm:px-6 py-2.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs text-[#92400E] z-10 shadow-2xs">
            <div className="flex items-start sm:items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-[#B45309] shrink-0 mt-0.5 sm:mt-0" />
              <div>
                <span className="font-semibold text-[#B45309]">Partial Ingestion Notice: </span>
                {(isComparison
                  ? multiDocDetails.filter((d) => d.status === "partial")
                  : docDetails?.status === "partial"
                  ? [docDetails]
                  : []
                ).map((pd, idx) => (
                  <span key={pd.document_id}>
                    {idx > 0 && "; "}
                    <span className="font-mono font-bold text-ink">{pd.filename}</span>
                    {pd.error_details && pd.error_details.length > 0
                      ? ` (${pd.error_details.map(formatUserFacingError).join("; ")})`
                      : " has unindexed modalities"}
                  </span>
                ))}
                <span className="text-ink-muted ml-1">
                  — Q&A will answer from available indexed modalities.
                </span>
              </div>
            </div>

            <div className="flex items-center gap-2 shrink-0 self-end sm:self-auto">
              {(isComparison
                ? multiDocDetails.filter((d) => d.status === "partial")
                : docDetails?.status === "partial"
                ? [docDetails]
                : []
              ).map((pd) => (
                <button
                  key={pd.document_id}
                  onClick={() => handleRetryDocument(pd.document_id)}
                  disabled={retryingDocId === pd.document_id}
                  title="Re-attempt ingestion for this document"
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-white hover:bg-amber-50 text-[#B45309] border border-[#FDE68A] hover:border-amber-400 font-mono text-[11px] font-semibold transition-all cursor-pointer shadow-2xs active:scale-95 disabled:opacity-50"
                >
                  <RotateCw className={`w-3 h-3 ${retryingDocId === pd.document_id ? "animate-spin" : ""}`} />
                  <span>{retryingDocId === pd.document_id ? "Retrying..." : "Retry Ingestion"}</span>
                </button>
              ))}
            </div>
          </div>
        )}

      {/* Scrollable Conversation Feed */}
      <div
        ref={chatContainerRef}
        className="flex-1 overflow-y-auto px-3 sm:px-6 md:px-8 py-5 md:py-10 scroll-smooth pb-56 md:pb-48"
      >
        <div className="max-w-[760px] mx-auto flex flex-col gap-6 md:gap-8">
          {/* Session Banner */}
          <div className="border-b border-fog pb-3.5 flex flex-col gap-2 w-full">
            <div className="flex flex-row items-center justify-between w-full gap-3">
              {/* Document Title & Session Info - Truncated on left */}
              <div className="flex items-center gap-2 overflow-hidden flex-1 min-w-0">
                <p className="font-mono text-xs text-ink-muted truncate">
                  {isComparison ? (
                    <>
                      Comparison across{" "}
                      <span className="font-semibold text-ink">
                        {comparisonDocuments.map((d) => d.filename).join(" & ")}
                      </span>
                    </>
                  ) : (
                    <>
                      Research session:{" "}
                      <span className="font-semibold text-ink truncate">
                        {primaryDoc?.filename || "Document"}
                      </span>
                    </>
                  )}
                </p>
              </div>

              {/* Action Buttons - Grouped on far right */}
              <div className="flex items-center gap-2 shrink-0">
                <button
                  type="button"
                  onClick={handleShareSession}
                  disabled={isSharing}
                  className="inline-flex items-center gap-1.5 p-2 lg:px-2.5 lg:py-1 min-w-[36px] min-h-[36px] lg:min-w-0 lg:min-h-0 justify-center rounded bg-white hover:bg-cotton border border-fog hover:border-lens-teal text-xs font-mono text-ink transition-all cursor-pointer shadow-2xs active:scale-95 disabled:opacity-50"
                  title="Generate shareable read-only snapshot for this conversation"
                >
                  {shareSuccess ? (
                    <>
                      <Check className="w-3.5 h-3.5 text-status-ready shrink-0" />
                      <span className="hidden lg:inline text-status-ready font-semibold">{shareSuccess}</span>
                    </>
                  ) : isSharing ? (
                    <>
                      <Loader2 className="w-3.5 h-3.5 animate-spin text-lens-teal shrink-0" />
                      <span className="hidden lg:inline">Generating...</span>
                    </>
                  ) : (
                    <>
                      <Share2 className="w-3.5 h-3.5 text-lens-teal shrink-0" />
                      <span className="hidden lg:inline">Share Link</span>
                    </>
                  )}
                </button>
              </div>
            </div>

            {shareError && (
              <div className="p-2 text-xs font-mono text-status-failed bg-red-50 border border-red-200 rounded w-full text-center">
                {shareError}
              </div>
            )}

            {isComparison && comparisonDocuments.length >= 3 && (
              <span className="self-start inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-cotton-subtle border border-fog text-[10px] font-mono text-ink-muted">
                Context budget: ~{Math.max(2, Math.floor(8 / comparisonDocuments.length))} chunks per document
              </span>
            )}
          </div>

          {/* Empty State Prompt Starters */}
          {messages.length === 0 && (
            <div className="py-8 flex flex-col items-center text-center gap-6 animate-in fade-in duration-150">
              <div className="w-12 h-12 rounded-full bg-lens-teal-light border border-lens-teal/20 flex items-center justify-center text-lens-teal shadow-xs">
                <Sparkles className="w-6 h-6" />
              </div>
              <div>
                <h2 className="font-serif text-xl md:text-2xl font-semibold text-ink">
                  {isComparison ? "Compare selected research documents" : "Ask a question about this document"}
                </h2>
                <p className="font-sans text-xs text-ink-muted mt-1 max-w-md">
                  {isComparison
                    ? "Inquire about cross-document contrasts, methodology differences, or metrics. Verifiable citations are linked to each document."
                    : "Inquire about methodology, key findings, equations, figures, or transcripts. Answers include verifiable citations."}
                </p>
              </div>

              <div className="w-full flex flex-col gap-2 max-w-lg mt-2">
                <span className="font-mono text-[10px] uppercase tracking-widest text-ink-faint text-left">
                  Suggested Comparative Questions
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
                      disabled={!!detailsError || isSending}
                      className="w-full text-left p-3 rounded bg-white hover:bg-lens-teal-light/40 border border-fog hover:border-lens-teal/40 transition-all font-sans text-xs text-ink flex items-center justify-between group shadow-2xs cursor-pointer active:scale-[0.99] disabled:opacity-50"
                    >
                      <span className="line-clamp-2 leading-relaxed">{starter}</span>
                      <ArrowUp className="w-3.5 h-3.5 text-ink-muted group-hover:text-lens-teal shrink-0 ml-2 rotate-45 group-hover:rotate-0 transition-transform" />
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
                      <MarkdownRenderer
                        content={msg.content}
                        className="text-sm md:text-base text-ink leading-relaxed"
                        onCitationClick={(cit) => handleCitationClick(cit, msg.id, msg.retrieved_contexts || [], true)}
                      />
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
                            (activeCitation?.label === cit || activeCitation?.pageNumber === cit || activeCitation?.timestamp === cit);
                          const isTimestamp = cit.includes(":");

                          // Determine document index in comparison mode
                          let docIdx = 0;
                          if (isComparison) {
                            const foundIdx = comparisonDocuments.findIndex((d) =>
                              cit.toLowerCase().includes(d.filename.toLowerCase())
                            );
                            if (foundIdx !== -1) docIdx = foundIdx;
                          }

                          // Locked token color schemes per document
                          let chipColorStyle = "";
                          if (isActive) {
                            chipColorStyle =
                              docIdx === 0
                                ? "border-lens-teal bg-lens-teal text-white shadow-xs ring-2 ring-lens-teal/50 ring-offset-1"
                                : docIdx === 1
                                ? "border-citation-gold bg-citation-gold text-white shadow-xs ring-2 ring-citation-gold/50 ring-offset-1"
                                : docIdx === 2
                                ? "border-purple-600 bg-purple-600 text-white shadow-xs ring-2 ring-purple-400 ring-offset-1"
                                : "border-amber-600 bg-amber-600 text-white shadow-xs ring-2 ring-amber-400 ring-offset-1";
                          } else {
                            chipColorStyle =
                              docIdx === 0
                                ? "border-lens-teal/40 bg-lens-teal-light text-lens-teal hover:bg-lens-teal hover:text-white"
                                : docIdx === 1
                                ? "border-citation-gold/50 bg-citation-gold-light text-citation-gold hover:bg-citation-gold hover:text-white"
                                : docIdx === 2
                                ? "border-purple-300 bg-purple-50 text-purple-700 hover:bg-purple-600 hover:text-white"
                                : "border-amber-300 bg-amber-50 text-amber-800 hover:bg-amber-600 hover:text-white";
                          }

                          return (
                            <button
                              key={idx}
                              onClick={() =>
                                handleCitationClick(cit, msg.id, msg.retrieved_contexts, true)
                              }
                              className={`group flex items-center gap-1.5 px-2.5 py-1 rounded-sm border transition-all active:scale-95 cursor-pointer shadow-2xs ${chipColorStyle}`}
                              title={`Inspect source for ${cit}`}
                            >
                              {isTimestamp ? (
                                <Clock className="w-3 h-3 shrink-0" />
                              ) : (
                                <BookOpen className="w-3 h-3 shrink-0" />
                              )}
                              <span className="font-mono text-xs font-semibold tracking-wide truncate max-w-[240px]">
                                [{cit}]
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
          <div ref={bottomAnchorRef} className="h-60 md:h-48 shrink-0" aria-hidden="true" />
        </div>
      </div>

      {/* Sticky Bottom Input Bar */}
      <div className="w-full bg-gradient-to-t from-cotton via-cotton/95 to-transparent pt-4 pb-3 sm:pb-5 px-3 sm:px-6 md:px-8 absolute bottom-0 left-0 z-10 pointer-events-none">
        <div className="max-w-[760px] mx-auto bg-white border border-fog rounded-sm shadow-sm focus-within:border-lens-teal focus-within:ring-1 focus-within:ring-lens-teal transition-all pointer-events-auto">
          {/* Grounded Badge Header */}
          <div className="flex items-center justify-between px-3 py-1.5 border-b border-fog bg-[#FAFAFA]">
            <div className="flex items-center gap-1.5 text-lens-teal min-w-0">
              <ShieldCheck className="w-3.5 h-3.5 shrink-0" />
              <span className="font-mono text-[9px] sm:text-[10px] uppercase tracking-widest text-ink-muted font-medium truncate">
                {isComparison ? "Comparative Engine" : "Grounded Engine"}
              </span>
            </div>
            <span className="font-mono text-[9px] sm:text-[10px] text-ink-faint truncate max-w-[130px] sm:max-w-[280px]">
              {isComparison
                ? comparisonDocuments.map((d) => d.filename).join(" vs ")
                : primaryDoc?.filename}
            </span>
          </div>

          {/* Textarea Input and Send Action */}
          <div className="relative flex items-end p-2 sm:p-2.5">
            <textarea
              ref={textareaRef}
              value={inputValue}
              onChange={handleTextareaInput}
              onKeyDown={handleKeyDown}
              disabled={!!detailsError || isSending}
              placeholder={
                detailsError
                  ? "Comparison session unavailable..."
                  : isComparison
                  ? "Ask a comparison question..."
                  : "Ask a question about this document..."
              }
              rows={1}
              className="w-full bg-transparent border-none focus:outline-none resize-none font-sans text-xs sm:text-sm text-ink placeholder:text-ink-faint py-1.5 pl-2 pr-10 sm:pr-12 max-h-[140px] disabled:opacity-50 disabled:cursor-not-allowed"
            />

            <button
              onClick={() => handleSendMessage()}
              disabled={!inputValue.trim() || isSending || !!detailsError}
              className="absolute right-2 sm:right-3 bottom-2 sm:bottom-3 w-7 h-7 sm:w-8 sm:h-8 bg-lens-teal hover:bg-lens-teal-dark disabled:bg-fog disabled:cursor-not-allowed text-white flex items-center justify-center rounded-sm transition-all active:scale-95 shadow-xs cursor-pointer"
              title="Send query"
            >
              <ArrowUp className="w-3.5 h-3.5 sm:w-4 sm:h-4" />
            </button>
          </div>
        </div>

        <div className="hidden sm:block max-w-[760px] mx-auto text-center mt-1.5">
          <p className="font-mono text-[10px] uppercase tracking-wider text-ink-faint">
            Responses are synthesized from retrieved context and verifiable via citations.
          </p>
        </div>
      </div>
    </section>
  );
}
