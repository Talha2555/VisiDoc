"use client";

import React, { useState } from "react";
import {
  Layers,
  Maximize2,
  X,
  Quote,
  Copy,
  Check,
  BookOpen,
  Clock,
} from "lucide-react";

export interface ActiveCitation {
  label: string;
  contextText: string;
  pageNumber?: string;
  timestamp?: string;
  chunkIndex?: number;
  messageId: string;
}

interface SourceViewerPanelProps {
  activeCitation: ActiveCitation | null;
  isOpen: boolean;
  onClose: () => void;
  documentFilename?: string;
}

export function SourceViewerPanel({
  activeCitation,
  isOpen,
  onClose,
  documentFilename,
}: SourceViewerPanelProps) {
  const [isExpandedModal, setIsExpandedModal] = useState(false);
  const [copiedContext, setCopiedContext] = useState(false);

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
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4 animate-in fade-in duration-150">
          <div className="bg-white border border-fog rounded-md max-w-2xl w-full max-h-[85vh] flex flex-col shadow-2xl animate-in zoom-in-95 duration-150">
            <div className="p-4 border-b border-fog flex justify-between items-center bg-cotton">
              <div className="flex items-center gap-2">
                <Layers className="w-4 h-4 text-citation-gold" />
                <span className="font-serif font-semibold text-sm text-ink">
                  {activeCitation.label} — Grounded Context
                </span>
              </div>
              <button
                onClick={() => setIsExpandedModal(false)}
                className="p-1 text-ink-muted hover:text-ink hover:bg-white rounded transition-colors cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="p-6 overflow-y-auto font-sans text-sm text-ink leading-relaxed space-y-4">
              <div className="p-4 bg-citation-gold-light border-l-2 border-citation-gold rounded text-xs font-mono text-ink">
                <span className="font-semibold block text-citation-gold mb-1">
                  SOURCE METADATA
                </span>
                <p>Document: {documentFilename || "Active Document"}</p>
                {activeCitation.pageNumber && <p>Page: {activeCitation.pageNumber}</p>}
                {activeCitation.timestamp && <p>Timestamp: {activeCitation.timestamp}</p>}
              </div>

              <div className="prose prose-sm max-w-none whitespace-pre-wrap font-sans text-ink">
                {activeCitation.contextText}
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

      {/* Right Aside Panel Container */}
      <aside className="fixed lg:relative inset-y-0 right-0 z-30 w-full sm:w-[380px] lg:w-[400px] border-l border-fog bg-white flex flex-col h-full shrink-0 shadow-xl lg:shadow-none transition-all duration-200">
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
                className="p-1 text-ink-muted hover:text-lens-teal transition-colors rounded cursor-pointer"
                title="Expand source view"
              >
                <Maximize2 className="w-3.5 h-3.5" />
              </button>
            )}
            <button
              onClick={onClose}
              className="p-1 text-ink-muted hover:text-ink hover:bg-white rounded transition-colors cursor-pointer"
              title="Close panel"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Source Content Stream */}
        <div className="flex-1 overflow-y-auto p-4 md:p-5 flex flex-col gap-5">
          {activeCitation ? (
            <>
              {/* Highlighted Excerpt Quote */}
              <div className="relative p-4 rounded bg-citation-gold-light border-l-2 border-citation-gold text-ink">
                <Quote className="w-6 h-6 text-citation-gold/30 absolute top-2 right-2" />
                <div className="flex items-center justify-between mb-2">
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

              {/* Full Retrieved Segment */}
              <div>
                <span className="font-mono text-[10px] uppercase tracking-widest text-ink-faint block mb-2">
                  Full Retrieved Segment
                </span>
                <div className="p-3.5 bg-cotton rounded border border-fog text-xs font-sans text-ink leading-relaxed whitespace-pre-wrap">
                  {activeCitation.contextText}
                </div>
              </div>
            </>
          ) : (
            /* Empty State */
            <div className="flex-1 flex flex-col items-center justify-center text-center p-6 my-auto">
              <Layers className="w-8 h-8 text-fog-dark mb-3 stroke-[1.5]" />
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
    </>
  );
}
