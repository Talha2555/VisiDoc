"use client";

import React, { useState } from "react";
import {
  FileText,
  Volume2,
  Video,
  CheckCircle2,
  AlertCircle,
  AlertTriangle,
  Loader2,
  X,
  Copy,
  Check,
  Calendar,
  ExternalLink,
} from "lucide-react";
import { DocumentItem, DocumentStatusResponse } from "@/lib/api";
import { formatUserFacingError } from "@/lib/utils";

interface DocumentDetailsModalProps {
  doc: DocumentItem | DocumentStatusResponse | null;
  onClose: () => void;
  onSelectDoc?: (doc: DocumentItem) => void;
}

export function DocumentDetailsModal({
  doc,
  onClose,
  onSelectDoc,
}: DocumentDetailsModalProps) {
  const [copied, setCopied] = useState(false);

  if (!doc) return null;

  const handleCopy = () => {
    if (doc.filename) {
      navigator.clipboard.writeText(doc.filename);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const getModalityIcon = (modality?: string) => {
    if (modality === "audio") return <Volume2 className="w-5 h-5 text-purple-600" />;
    if (modality === "video") return <Video className="w-5 h-5 text-amber-600" />;
    return <FileText className="w-5 h-5 text-blue-600" />;
  };

  const modalityLabel =
    doc.modality === "audio"
      ? "Audio Recording"
      : doc.modality === "video"
      ? "Video Recording"
      : doc.modality === "image"
      ? "Image Figure"
      : "PDF Document";

  const formattedErrors = (doc.error_details || []).map(formatUserFacingError);

  const formattedDate = doc.created_at
    ? new Date(doc.created_at).toLocaleString(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
      })
    : "Recently Added";

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-xs p-4 animate-in fade-in duration-150"
      onClick={onClose}
    >
      <div
        className="bg-white border border-fog rounded-lg max-w-lg w-full p-5 sm:p-6 shadow-2xl animate-in zoom-in-95 duration-150 text-ink"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between pb-3.5 border-b border-fog">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded bg-cotton-subtle border border-fog flex items-center justify-center">
              {getModalityIcon(doc.modality)}
            </div>
            <div>
              <h3 className="font-serif font-semibold text-base text-ink leading-tight">
                Document Overview
              </h3>
              <p className="font-sans text-[11px] text-ink-muted">
                Full title and archival metadata
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 text-ink-muted hover:text-ink hover:bg-cotton-subtle rounded transition-colors cursor-pointer"
            title="Close"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Full Filename Card */}
        <div className="my-4">
          <label className="block font-mono text-[10px] uppercase font-bold text-ink-faint tracking-wider mb-1.5">
            Full Document Filename
          </label>
          <div className="bg-cotton p-3 rounded border border-fog flex items-start justify-between gap-2 shadow-2xs">
            <p className="font-mono text-xs sm:text-sm text-ink font-semibold break-all select-text leading-relaxed">
              {doc.filename}
            </p>
            <button
              onClick={handleCopy}
              className="p-1.5 text-ink-muted hover:text-lens-teal hover:bg-white rounded transition-colors shrink-0 cursor-pointer"
              title="Copy filename"
            >
              {copied ? (
                <Check className="w-4 h-4 text-status-ready" />
              ) : (
                <Copy className="w-4 h-4" />
              )}
            </button>
          </div>
        </div>

        {/* Metadata Grid */}
        <div className="grid grid-cols-2 gap-3 mb-4 text-xs">
          <div className="p-2.5 bg-cotton-subtle rounded border border-fog">
            <span className="block font-mono text-[10px] text-ink-faint uppercase tracking-wider mb-0.5">
              Modality Type
            </span>
            <span className="font-sans font-medium text-ink flex items-center gap-1.5">
              {modalityLabel}
            </span>
          </div>

          <div className="p-2.5 bg-cotton-subtle rounded border border-fog">
            <span className="block font-mono text-[10px] text-ink-faint uppercase tracking-wider mb-0.5">
              Ingestion Status
            </span>
            <div className="flex items-center gap-1.5 mt-0.5">
              {doc.status === "ready" ? (
                <span className="inline-flex items-center gap-1 text-status-ready font-semibold font-mono text-[11px]">
                  <CheckCircle2 className="w-3.5 h-3.5" /> Ready
                </span>
              ) : doc.status === "partial" ? (
                <span className="inline-flex items-center gap-1 text-[#B45309] font-semibold font-mono text-[11px]">
                  <AlertTriangle className="w-3.5 h-3.5" /> Partial
                </span>
              ) : doc.status === "failed" ? (
                <span className="inline-flex items-center gap-1 text-status-failed font-semibold font-mono text-[11px]">
                  <AlertCircle className="w-3.5 h-3.5" /> Failed
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 text-lens-teal font-semibold font-mono text-[11px]">
                  <Loader2 className="w-3.5 h-3.5 animate-spin" /> Ingesting
                </span>
              )}
            </div>
          </div>

          <div className="col-span-2 p-2.5 bg-cotton-subtle rounded border border-fog flex items-center justify-between">
            <span className="font-mono text-[10px] text-ink-faint uppercase tracking-wider">
              Uploaded On
            </span>
            <span className="font-mono text-[11px] text-ink-muted flex items-center gap-1">
              <Calendar className="w-3 h-3 text-ink-faint" />
              {formattedDate}
            </span>
          </div>
        </div>

        {/* Error Details (if applicable) */}
        {formattedErrors.length > 0 && (
          <div className="mb-4 p-3 bg-amber-50/70 border border-amber-200 rounded text-xs">
            <div className="flex items-center gap-1.5 text-amber-800 font-semibold mb-1">
              <AlertTriangle className="w-3.5 h-3.5 text-amber-600 shrink-0" />
              <span>Ingestion Notice</span>
            </div>
            <ul className="list-disc list-inside text-amber-900 space-y-0.5 text-[11px]">
              {formattedErrors.map((err, i) => (
                <li key={i}>{err}</li>
              ))}
            </ul>
          </div>
        )}

        {/* Footer Actions */}
        <div className="flex items-center justify-end gap-2.5 pt-2 border-t border-fog">
          <button
            onClick={onClose}
            className="px-4 py-2 rounded border border-fog text-xs font-medium text-ink hover:bg-cotton-subtle transition-colors cursor-pointer"
          >
            Close
          </button>
          {onSelectDoc && "status" in doc && (
            <button
              onClick={() => {
                onSelectDoc(doc as DocumentItem);
                onClose();
              }}
              className="flex items-center gap-1.5 px-4 py-2 rounded bg-lens-teal hover:bg-lens-teal-dark text-white text-xs font-medium transition-colors cursor-pointer shadow-xs active:scale-95"
            >
              <span>Open in Workspace</span>
              <ExternalLink className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
