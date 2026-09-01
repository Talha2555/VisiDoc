"use client";

import React, { useState, useEffect } from "react";
import {
  Layers,
  Maximize2,
  X,
  Quote,
  Copy,
  Check,
  BookOpen,
  Clock,
  FileText,
  ZoomIn,
  ZoomOut,
  RotateCcw,
  Loader2,
  AlertCircle,
  Eye,
} from "lucide-react";
import { api, DocumentItem } from "@/lib/api";

export interface ActiveCitation {
  label: string;
  contextText: string;
  pageNumber?: string;
  timestamp?: string;
  chunkIndex?: number;
  messageId: string;
  documentId?: string;
  documentFilename?: string;
  docModality?: string;
}

interface SourceViewerPanelProps {
  activeCitation: ActiveCitation | null;
  isOpen: boolean;
  onClose: () => void;
  documentFilename?: string;
  documentId?: string;
  docModality?: string;
  comparisonDocuments?: DocumentItem[];
}

/**
 * Hardened page number resolution from active citation payload or label.
 */
export const resolvePageNumber = (cit: any, fallback: number = 1): number => {
  if (!cit) return fallback;

  // 1. Direct numeric properties
  if (typeof cit.page_number === "number" && !isNaN(cit.page_number) && cit.page_number > 0) return cit.page_number;
  if (typeof cit.page === "number" && !isNaN(cit.page) && cit.page > 0) return cit.page;
  if (typeof cit.pageNumber === "number" && !isNaN(cit.pageNumber) && cit.pageNumber > 0) return cit.pageNumber;

  // 2. String properties ("12", "Pg. 12", "[Pg. 12]", "[12]", "Attention.pdf, Pg. 12", "Doc, 12")
  const candidates = [cit.page_number, cit.page, cit.pageNumber, cit.citation, cit.label];
  for (const candidate of candidates) {
    if (typeof candidate === "string" && candidate.trim().length > 0) {
      // First check for explicit pg / page match or comma-page pattern: e.g. "Pg. 12", "page 12", ", 12", "[12]"
      const explicitMatch = candidate.match(/(?:pg\.?|page|pages)\s*(\d+)|\,\s*(?:pg\.?|page)?\s*(\d+)|\[\s*(\d+)\s*\]/i);
      if (explicitMatch) {
        const numStr = explicitMatch[1] || explicitMatch[2] || explicitMatch[3];
        if (numStr) {
          const parsed = parseInt(numStr, 10);
          if (!isNaN(parsed) && parsed > 0) return parsed;
        }
      }

      // If candidate is a pure number or contains digits (and is not a timestamp like "01:23")
      if (!candidate.includes(":")) {
        const anyDigits = candidate.match(/\b\d+\b/) || candidate.match(/\d+/);
        if (anyDigits) {
          const parsed = parseInt(anyDigits[0], 10);
          if (!isNaN(parsed) && parsed > 0) return parsed;
        }
      }
    }
  }

  return fallback;
};

export function SourceViewerPanel({
  activeCitation,
  isOpen,
  onClose,
  documentFilename,
  documentId,
  docModality,
  comparisonDocuments = [],
}: SourceViewerPanelProps) {
  const [isExpandedModal, setIsExpandedModal] = useState(false);
  const [copiedContext, setCopiedContext] = useState(false);
  const [activeTab, setActiveTab] = useState<"page" | "excerpt">("page");
  const [manualDocId, setManualDocId] = useState<string | null>(null);
  
  // PDF Page image state
  const [pageImageUrl, setPageImageUrl] = useState<string | null>(null);
  const [loadingPage, setLoadingPage] = useState(false);
  const [pageError, setPageError] = useState(false);
  const [zoomLevel, setZoomLevel] = useState(1.0);

  const isComparison = comparisonDocuments.length > 1;

  // Auto-switch to citation's document when activeCitation updates
  useEffect(() => {
    if (activeCitation?.documentId) {
      setManualDocId(activeCitation.documentId);
    }
  }, [activeCitation?.documentId, activeCitation?.messageId]);

  const effectiveDocId = manualDocId || activeCitation?.documentId || documentId;
  const currentDocObj = comparisonDocuments.find((d) => d.id === effectiveDocId);
  const effectiveDocFilename = currentDocObj?.filename || activeCitation?.documentFilename || documentFilename;
  const effectiveModality = currentDocObj?.modality || activeCitation?.docModality || docModality;

  // Extract page number from citation or fallback to Page 1 for PDFs
  const pageNum = React.useMemo(() => {
    if (effectiveModality === "video" || effectiveModality === "audio") {
      return null;
    }
    return resolvePageNumber(activeCitation, 1);
  }, [activeCitation, effectiveModality]);

  const isPdfCitation = effectiveModality !== "video" && effectiveModality !== "audio" && (pageNum !== null || !activeCitation?.timestamp);

  // Fetch rendered PDF page image whenever citation or active document changes
  useEffect(() => {
    let objectUrl: string | null = null;
    setZoomLevel(1.0);

    if (isOpen && effectiveDocId && pageNum !== null && isPdfCitation) {
      setLoadingPage(true);
      setPageError(false);

      const snippet = activeCitation?.contextText || "";

      api
        .fetchDocumentPageBlob(effectiveDocId, pageNum, snippet)
        .then((blob) => {
          objectUrl = URL.createObjectURL(blob);
          setPageImageUrl(objectUrl);
          setLoadingPage(false);
        })
        .catch((err) => {
          console.warn("Failed to load PDF page image:", err);
          setPageError(true);
          setLoadingPage(false);
        });
    } else {
      setPageImageUrl(null);
      setLoadingPage(false);
      setPageError(false);
    }

    return () => {
      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
    };
  }, [isOpen, effectiveDocId, pageNum, isPdfCitation, activeCitation?.contextText, activeCitation?.messageId]);

  const handleCopyExcerpt = () => {
    if (!activeCitation?.contextText) return;
    navigator.clipboard.writeText(activeCitation.contextText);
    setCopiedContext(true);
    setTimeout(() => setCopiedContext(false), 2000);
  };

  if (!isOpen) return null;

  return (
    <>
      {/* Expanded Modal Preview */}
      {isExpandedModal && activeCitation && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-xs p-4 animate-in fade-in duration-150">
          <div className="bg-white border border-fog rounded-md max-w-4xl w-full max-h-[90vh] flex flex-col shadow-2xl animate-in zoom-in-95 duration-150 overflow-hidden">
            <div className="p-4 border-b border-fog flex justify-between items-center bg-cotton">
              <div className="flex items-center gap-2">
                <Layers className="w-4 h-4 text-citation-gold" />
                <span className="font-serif font-semibold text-sm text-ink">
                  {activeCitation.label} — Grounded Source Context
                </span>
              </div>
              <button
                onClick={() => setIsExpandedModal(false)}
                className="p-1 text-ink-muted hover:text-ink hover:bg-white rounded transition-colors cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* Modal Body */}
            <div className="p-6 overflow-y-auto flex flex-col lg:flex-row gap-6">
              {/* Left Column: High-DPI PDF Page Image with Multi-Tier Highlights */}
              {isPdfCitation && pageImageUrl && (
                <div className="flex-1 flex flex-col items-center gap-2">
                  <div className="w-full flex justify-between items-center text-xs font-mono text-ink-muted mb-1">
                    <span>Page {pageNum} (Grounded Highlight)</span>
                    <span className="text-[10px] bg-white px-1.5 py-0.5 rounded border border-fog">PyMuPDF 150 DPI</span>
                  </div>
                  <img
                    src={pageImageUrl}
                    alt={`Rendered Page ${pageNum}`}
                    className="w-full h-auto object-contain rounded shadow-sm border border-fog bg-white"
                  />
                </div>
              )}

              {/* Right Column: Source Metadata & Excerpt */}
              <div className={`flex flex-col gap-4 ${isPdfCitation && pageImageUrl ? "lg:w-1/2" : "w-full"}`}>
                <div className="p-4 bg-citation-gold-light border-l-2 border-citation-gold rounded text-xs font-mono text-ink">
                  <span className="font-semibold block text-citation-gold mb-1">
                    SOURCE METADATA
                  </span>
                  <p className="truncate font-semibold">Document: {effectiveDocFilename || "Active Document"}</p>
                  {activeCitation.pageNumber && <p>Page: {activeCitation.pageNumber}</p>}
                  {activeCitation.timestamp && <p>Timestamp: {activeCitation.timestamp}</p>}
                </div>

                <div>
                  <span className="font-mono text-[10px] uppercase tracking-widest text-ink-faint block mb-2">
                    Exact Retrieved Context
                  </span>
                  <div className="prose prose-sm max-w-none p-4 bg-cotton rounded border border-fog text-xs font-sans text-ink leading-relaxed whitespace-pre-wrap max-h-[45vh] overflow-y-auto">
                    {activeCitation.contextText}
                  </div>
                </div>
              </div>
            </div>

            <div className="p-4 border-t border-fog bg-cotton flex justify-end gap-2">
              <button
                onClick={handleCopyExcerpt}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-white border border-fog hover:border-lens-teal text-xs font-mono text-ink rounded transition-all cursor-pointer active:scale-95"
              >
                {copiedContext ? <Check className="w-3.5 h-3.5 text-status-ready" /> : <Copy className="w-3.5 h-3.5" />}
                {copiedContext ? "Copied to Clipboard" : "Copy Excerpt"}
              </button>
              <button
                onClick={() => setIsExpandedModal(false)}
                className="px-4 py-1.5 bg-lens-teal hover:bg-lens-teal-dark text-white text-xs font-medium rounded transition-all cursor-pointer"
              >
                Close Preview
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Mobile Slide-Over Backdrop */}
      <div
        onClick={onClose}
        className="fixed inset-0 bg-black/40 z-40 lg:hidden backdrop-blur-2xs animate-in fade-in duration-150"
      />

      {/* Right Aside Panel Container */}
      <aside className="fixed lg:relative inset-y-0 right-0 z-50 w-full sm:w-[380px] lg:w-[420px] border-l border-fog bg-white flex flex-col h-full shrink-0 shadow-2xl lg:shadow-none transition-all duration-200">
        {/* Source Panel Header */}
        <div className="p-3.5 px-4 border-b border-fog flex justify-between items-center bg-cotton shrink-0">
          <div className="flex items-center gap-2 overflow-hidden">
            <Layers className="w-4 h-4 text-citation-gold shrink-0" />
            <span className="font-mono text-xs uppercase tracking-widest text-ink font-semibold truncate">
              {activeCitation?.label || "Source Viewer"}
            </span>
          </div>
          <div className="flex items-center gap-1.5">
            {activeCitation && (
              <button
                onClick={() => setIsExpandedModal(true)}
                className="p-1 text-ink-muted hover:text-lens-teal transition-colors rounded cursor-pointer"
                title="Expand source view"
              >
                <Maximize2 className="w-3.5 h-3.5" />
              </button>
            )}
            <button
              onClick={onClose}
              className="flex items-center gap-1 px-2 py-1 bg-white hover:bg-cotton border border-fog hover:border-fog-dark rounded text-xs font-sans text-ink transition-all cursor-pointer shadow-2xs active:scale-95"
              title="Close Source Panel"
            >
              <X className="w-3.5 h-3.5 text-ink-muted" />
              <span className="font-medium text-[11px]">Close</span>
            </button>
          </div>
        </div>

        {/* Multi-Document Tab Bar (when in comparison mode) */}
        {isComparison && (
          <div className="flex border-b border-fog bg-cotton shrink-0 overflow-x-auto">
            {comparisonDocuments.map((doc, idx) => {
              const isSelectedTab = effectiveDocId === doc.id;
              const tabColorStyle = isSelectedTab
                ? idx === 0
                  ? "border-b-2 border-lens-teal text-lens-teal bg-lens-teal-light/60 font-semibold"
                  : idx === 1
                  ? "border-b-2 border-citation-gold text-citation-gold bg-citation-gold-light/80 font-semibold"
                  : idx === 2
                  ? "border-b-2 border-purple-500 text-purple-700 bg-purple-50 font-semibold"
                  : "border-b-2 border-amber-500 text-amber-800 bg-amber-50 font-semibold"
                : "border-b-2 border-transparent text-ink-muted hover:bg-cotton-subtle hover:text-ink font-medium";

              return (
                <button
                  key={doc.id}
                  onClick={() => setManualDocId(doc.id)}
                  className={`flex-1 min-w-[120px] py-2 px-2.5 text-center text-xs font-sans transition-colors flex items-center justify-center gap-1.5 cursor-pointer truncate ${tabColorStyle}`}
                  title={doc.filename}
                >
                  <span className="font-mono text-[10px] uppercase font-bold">Doc {String.fromCharCode(65 + idx)}:</span>
                  <span className="truncate max-w-[100px]">{doc.filename}</span>
                </button>
              );
            })}
          </div>
        )}

        {/* Tab switcher if PDF */}
        {isPdfCitation && pageNum !== null && (
          <div className="flex border-b border-fog bg-cotton/50 px-4 pt-2 gap-2 text-xs font-mono shrink-0">
            <button
              onClick={() => setActiveTab("page")}
              className={`pb-2 px-2 flex items-center gap-1.5 border-b-2 transition-colors cursor-pointer ${
                activeTab === "page"
                  ? "border-lens-teal text-lens-teal font-semibold"
                  : "border-transparent text-ink-muted hover:text-ink"
              }`}
            >
              <Eye className="w-3.5 h-3.5" />
              Page View
            </button>
            <button
              onClick={() => setActiveTab("excerpt")}
              className={`pb-2 px-2 flex items-center gap-1.5 border-b-2 transition-colors cursor-pointer ${
                activeTab === "excerpt"
                  ? "border-lens-teal text-lens-teal font-semibold"
                  : "border-transparent text-ink-muted hover:text-ink"
              }`}
            >
              <FileText className="w-3.5 h-3.5" />
              Text Excerpt
            </button>
          </div>
        )}

        {/* Source Content Stream */}
        <div className="flex-1 overflow-y-auto p-4 flex flex-col gap-4">
          {isPdfCitation && pageNum !== null ? (
            <div className="flex flex-col gap-3">
              {/* Page Toolbar */}
              <div className="flex items-center justify-between bg-cotton p-2 rounded border border-fog text-xs font-mono">
                <span className="font-semibold text-ink flex items-center gap-1">
                  <BookOpen className="w-3.5 h-3.5 text-citation-gold" />
                  PAGE {pageNum}
                  {!activeCitation && <span className="text-[10px] text-ink-faint font-normal ml-1">(Document Overview)</span>}
                </span>
                <div className="flex items-center gap-1">
                  <button
                    onClick={() => setZoomLevel((z) => Math.max(0.75, z - 0.25))}
                    disabled={zoomLevel <= 0.75}
                    className="p-1 hover:bg-white rounded border border-transparent hover:border-fog text-ink-muted hover:text-ink disabled:opacity-40 cursor-pointer"
                    title="Zoom out"
                  >
                    <ZoomOut className="w-3.5 h-3.5" />
                  </button>
                  <span className="text-[10px] text-ink-muted px-1">
                    {Math.round(zoomLevel * 100)}%
                  </span>
                  <button
                    onClick={() => setZoomLevel((z) => Math.min(2.0, z + 0.25))}
                    disabled={zoomLevel >= 2.0}
                    className="p-1 hover:bg-white rounded border border-transparent hover:border-fog text-ink-muted hover:text-ink disabled:opacity-40 cursor-pointer"
                    title="Zoom in"
                  >
                    <ZoomIn className="w-3.5 h-3.5" />
                  </button>
                  {zoomLevel !== 1.0 && (
                    <button
                      onClick={() => setZoomLevel(1.0)}
                      className="p-1 hover:bg-white rounded border border-transparent hover:border-fog text-ink-muted hover:text-ink ml-1 cursor-pointer"
                      title="Reset zoom"
                    >
                      <RotateCcw className="w-3 h-3" />
                    </button>
                  )}
                </div>
              </div>

              {/* Rendered PDF Page Canvas Container */}
              <div className="relative bg-cotton rounded border border-fog min-h-[260px] flex items-center justify-center overflow-auto max-h-[50vh] p-2">
                {loadingPage ? (
                  <div className="flex flex-col items-center justify-center gap-2 py-10 text-lens-teal">
                    <Loader2 className="w-6 h-6 animate-spin" />
                    <span className="font-mono text-xs text-ink-muted">Rendering page {pageNum}...</span>
                  </div>
                ) : pageError || !pageImageUrl ? (
                  <div className="flex flex-col items-center justify-center gap-2 py-8 text-center p-4 text-ink-muted">
                    <AlertCircle className="w-6 h-6 text-amber-500" />
                    <span className="font-sans text-xs">Could not render page image preview.</span>
                    {activeCitation?.contextText && (
                      <button
                        onClick={() => setActiveTab("excerpt")}
                        className="font-mono text-[11px] text-lens-teal hover:underline mt-1 cursor-pointer"
                      >
                        Switch to Text Excerpt &rarr;
                      </button>
                    )}
                  </div>
                ) : (
                  <div
                    style={{ transform: `scale(${zoomLevel})`, transformOrigin: "top center" }}
                    className="transition-transform duration-150 w-full flex justify-center"
                  >
                    <img
                      src={pageImageUrl}
                      alt={`Rendered PDF page ${pageNum}`}
                      className="w-full h-auto object-contain rounded shadow-xs border border-fog/80 bg-white"
                    />
                  </div>
                )}
              </div>

              {/* Highlighted Excerpt Quote if Citation Active */}
              {activeCitation && activeCitation.contextText ? (
                <div className="relative p-3.5 rounded bg-citation-gold-light border-l-2 border-citation-gold text-ink">
                  <Quote className="w-5 h-5 text-citation-gold/30 absolute top-2 right-2" />
                  <div className="flex items-center justify-between mb-1.5">
                    <div className="flex items-center gap-1.5">
                      {activeCitation.timestamp ? (
                        <Clock className="w-3.5 h-3.5 text-citation-gold" />
                      ) : (
                        <BookOpen className="w-3.5 h-3.5 text-citation-gold" />
                      )}
                      <span className="font-mono text-[11px] font-semibold text-citation-gold uppercase tracking-wider">
                        {activeCitation.label}
                      </span>
                    </div>
                    <button
                      onClick={handleCopyExcerpt}
                      className="p-1 text-ink-faint hover:text-ink transition-colors rounded cursor-pointer"
                      title="Copy excerpt"
                    >
                      {copiedContext ? (
                        <Check className="w-3.5 h-3.5 text-status-ready" />
                      ) : (
                        <Copy className="w-3.5 h-3.5" />
                      )}
                    </button>
                  </div>
                  <p className="font-sans text-xs italic leading-relaxed text-ink line-clamp-4">
                    &ldquo;{activeCitation.contextText}&rdquo;
                  </p>
                </div>
              ) : null}

              {/* Full Retrieved Segment (if on excerpt tab) */}
              {activeTab === "excerpt" && activeCitation?.contextText && (
                <div>
                  <span className="font-mono text-[10px] uppercase tracking-widest text-ink-faint block mb-2">
                    Full Retrieved Segment
                  </span>
                  <div className="p-3 bg-cotton rounded border border-fog text-xs font-sans text-ink leading-relaxed whitespace-pre-wrap max-h-[30vh] overflow-y-auto">
                    {activeCitation.contextText}
                  </div>
                </div>
              )}
            </div>
          ) : activeCitation ? (
            /* Audio/Video Excerpt Mode */
            <div className="flex flex-col gap-3">
              <div className="relative p-3.5 rounded bg-citation-gold-light border-l-2 border-citation-gold text-ink">
                <Quote className="w-5 h-5 text-citation-gold/30 absolute top-2 right-2" />
                <div className="flex items-center justify-between mb-1.5">
                  <div className="flex items-center gap-1.5">
                    {activeCitation.timestamp ? (
                      <Clock className="w-3.5 h-3.5 text-citation-gold" />
                    ) : (
                      <BookOpen className="w-3.5 h-3.5 text-citation-gold" />
                    )}
                    <span className="font-mono text-[11px] font-semibold text-citation-gold uppercase tracking-wider">
                      {activeCitation.label}
                    </span>
                  </div>
                  <button
                    onClick={handleCopyExcerpt}
                    className="p-1 text-ink-faint hover:text-ink transition-colors rounded cursor-pointer"
                    title="Copy excerpt"
                  >
                    {copiedContext ? (
                      <Check className="w-3.5 h-3.5 text-status-ready" />
                    ) : (
                      <Copy className="w-3.5 h-3.5" />
                    )}
                  </button>
                </div>
                {activeCitation.contextText && (
                  <p className="font-sans text-xs italic leading-relaxed text-ink line-clamp-4">
                    &ldquo;{activeCitation.contextText}&rdquo;
                  </p>
                )}
              </div>

              {activeCitation.contextText && (
                <div>
                  <span className="font-mono text-[10px] uppercase tracking-widest text-ink-faint block mb-2">
                    Full Retrieved Segment
                  </span>
                  <div className="p-3 bg-cotton rounded border border-fog text-xs font-sans text-ink leading-relaxed whitespace-pre-wrap max-h-[30vh] overflow-y-auto">
                    {activeCitation.contextText}
                  </div>
                </div>
              )}
            </div>
          ) : (
            /* Empty State */
            <div className="flex-1 flex flex-col items-center justify-center text-center p-6 my-auto">
              <Layers className="w-8 h-8 text-fog-dark mb-3 stroke-[1.5]" />
              <p className="font-serif text-sm font-semibold text-ink mb-1">
                No Source Selected
              </p>
              <p className="font-sans text-xs text-ink-faint max-w-[220px] leading-relaxed">
                Click any citation chip (e.g. <span className="font-mono text-citation-gold">[Pg. 5]</span>) in the assistant&apos;s answer to inspect the exact page rendering and grounded text.
              </p>
            </div>
          )}
        </div>

        {/* Mobile Sticky Close Bar */}
        <div className="lg:hidden p-3 border-t border-fog bg-cotton shrink-0">
          <button
            onClick={onClose}
            className="w-full py-2.5 px-4 bg-ink hover:bg-ink/90 text-white font-sans text-xs font-medium rounded shadow-xs transition-colors flex items-center justify-center gap-2 cursor-pointer active:scale-98"
          >
            <X className="w-4 h-4" />
            <span>Close Source Viewer</span>
          </button>
        </div>
      </aside>
    </>
  );
}
