"use client";

import React, { useRef, useState } from "react";

import {
  FileText,
  Volume2,
  Video,
  Upload,
  Loader2,
  CheckCircle2,
  AlertCircle,
  AlertTriangle,
  Sparkles,
  ArrowRight,
  ChevronDown,
  ChevronUp,
} from "lucide-react";
import { DocumentItem } from "@/lib/api";
import { formatUserFacingError } from "@/lib/utils";

interface StudioEmptyStateProps {
  onFileUpload: (file: File, modalityType: string) => Promise<void>;
  uploadingType: string | null;
  uploadError: string | null;
  uploadSuccess: string | null;
  onDismissError: () => void;
  recentDocuments: DocumentItem[];
  onSelectDocument: (doc: DocumentItem) => void;
}


export function StudioEmptyState({
  onFileUpload,
  uploadingType,
  uploadError,
  uploadSuccess,
  onDismissError,
  recentDocuments,
  onSelectDocument,
}: StudioEmptyStateProps) {
  const [showAll, setShowAll] = useState(false);
  const fileInputRefPdf = useRef<HTMLInputElement>(null);
  const fileInputRefAudio = useRef<HTMLInputElement>(null);
  const fileInputRefVideo = useRef<HTMLInputElement>(null);

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>, type: string) => {
    const file = e.target.files?.[0];
    if (file) {
      onFileUpload(file, type);
    }
    e.target.value = "";
  };

  return (
    <div className="flex-1 overflow-y-auto bg-cotton p-6 md:p-10 flex flex-col justify-between">
      {/* Hidden File Inputs */}
      <input
        type="file"
        ref={fileInputRefPdf}
        accept=".pdf"
        className="hidden"
        onChange={(e) => handleInputChange(e, "pdf")}
      />
      <input
        type="file"
        ref={fileInputRefAudio}
        accept=".mp3,.wav,.m4a"
        className="hidden"
        onChange={(e) => handleInputChange(e, "audio")}
      />
      <input
        type="file"
        ref={fileInputRefVideo}
        accept=".mp4,.mov,.avi,.mkv"
        className="hidden"
        onChange={(e) => handleInputChange(e, "video")}
      />

      <div className="max-w-4xl mx-auto w-full">
        {/* Welcome Header */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-citation-gold-light border border-citation-gold/30 text-citation-gold text-xs font-mono mb-3">
            <Sparkles className="w-3.5 h-3.5" />
            <span>Multimodal Research Studio</span>
          </div>
          <h1 className="font-serif text-3xl md:text-4xl font-bold text-ink tracking-tight mb-2">
            Welcome to VisiDoc
          </h1>
          <p className="font-sans text-xs sm:text-sm font-medium text-lens-teal mb-2.5">
            Every answer is backed by an exact page or timestamp you can verify yourself.
          </p>
          <p className="text-sm text-ink-muted max-w-xl mx-auto leading-relaxed">
            Select a document from your library on the left, or upload a filing, recording, or presentation below to begin citation-grounded inquiry.
          </p>
        </div>

        {/* Feedback Banners */}
        {uploadError && (
          <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded text-status-failed text-xs font-medium flex items-center justify-between shadow-xs">
            <div className="flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{uploadError}</span>
            </div>
            <button
              onClick={onDismissError}
              className="text-red-500 hover:text-red-800 text-xs underline font-mono ml-4 cursor-pointer"
            >
              Dismiss
            </button>
          </div>
        )}

        {uploadSuccess && (
          <div className="mb-6 p-4 bg-lens-teal-light border border-[#A3FAEF] rounded text-lens-teal text-xs font-medium flex items-center justify-between shadow-xs animate-in fade-in duration-200">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 shrink-0" />
              <span>{uploadSuccess}</span>
            </div>
            <span className="text-[11px] font-mono text-lens-teal/80 font-semibold">
              Live Ingestion
            </span>
          </div>
        )}

        {/* 3 Upload Modality Cards */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 md:gap-5 mb-10">
          {/* 1. PDF Paper */}
          <div
            onClick={() => !uploadingType && fileInputRefPdf.current?.click()}
            className="group relative bg-white border border-fog hover:border-lens-teal rounded-md p-5 transition-all duration-200 cursor-pointer shadow-xs hover:shadow-md active:scale-[0.99] flex flex-col justify-between"
          >
            <div>
              <div className="flex items-center justify-between mb-3">
                <div className="w-10 h-10 rounded bg-lens-teal-light group-hover:bg-lens-teal text-lens-teal group-hover:text-white flex items-center justify-center transition-all duration-200 shadow-xs">
                  {uploadingType === "pdf" ? (
                    <Loader2 className="w-5 h-5 animate-spin" />
                  ) : (
                    <FileText className="w-5 h-5" />
                  )}
                </div>
                <span className="text-[11px] font-mono text-ink-muted group-hover:text-lens-teal font-semibold">
                  .PDF
                </span>
              </div>
              <h3 className="font-serif font-semibold text-lg text-ink mb-1 group-hover:text-lens-teal transition-colors">
                PDF Document
              </h3>
              <p className="text-xs text-ink-muted leading-relaxed mb-4">
                Reads the full document, including tables, charts, and figures.
              </p>
            </div>

            <div className="pt-3 border-t border-cotton flex items-center justify-between text-xs font-medium text-lens-teal">
              <span className="inline-flex items-center">
                <Upload className="w-3.5 h-3.5 mr-1" />
                {uploadingType === "pdf" ? "Uploading..." : "Upload Document (.pdf)"}
              </span>
              <span className="font-mono text-[11px] text-ink-muted group-hover:text-lens-teal">
                Max 50MB
              </span>
            </div>
          </div>

          {/* 2. Audio Recording */}
          <div
            onClick={() => !uploadingType && fileInputRefAudio.current?.click()}
            className="group relative bg-white border border-fog hover:border-purple-600 rounded-md p-5 transition-all duration-200 cursor-pointer shadow-xs hover:shadow-md active:scale-[0.99] flex flex-col justify-between"
          >
            <div>
              <div className="flex items-center justify-between mb-3">
                <div className="w-10 h-10 rounded bg-purple-50 group-hover:bg-purple-600 text-purple-700 group-hover:text-white flex items-center justify-center transition-all duration-200 shadow-xs">
                  {uploadingType === "audio" ? (
                    <Loader2 className="w-5 h-5 animate-spin" />
                  ) : (
                    <Volume2 className="w-5 h-5" />
                  )}
                </div>
                <span className="text-[11px] font-mono text-ink-muted group-hover:text-purple-700 font-semibold">
                  .MP3 / .WAV
                </span>
              </div>
              <h3 className="font-serif font-semibold text-lg text-ink mb-1 group-hover:text-purple-700 transition-colors">
                Audio Recording
              </h3>
              <p className="text-xs text-ink-muted leading-relaxed mb-4">
                Ask questions about what was said — every answer points to the exact moment in the recording.
              </p>
            </div>

            <div className="pt-3 border-t border-cotton flex items-center justify-between text-xs font-medium text-purple-700">
              <span className="inline-flex items-center">
                <Upload className="w-3.5 h-3.5 mr-1" />
                {uploadingType === "audio" ? "Uploading..." : "Upload Audio"}
              </span>
              <span className="font-mono text-[11px] text-ink-muted group-hover:text-purple-700">
                Max 100MB
              </span>
            </div>
          </div>

          {/* 3. Video Presentation */}
          <div
            onClick={() => !uploadingType && fileInputRefVideo.current?.click()}
            className="group relative bg-white border border-fog hover:border-amber-600 rounded-md p-5 transition-all duration-200 cursor-pointer shadow-xs hover:shadow-md active:scale-[0.99] flex flex-col justify-between"
          >
            <div>
              <div className="flex items-center justify-between mb-3">
                <div className="w-10 h-10 rounded bg-amber-50 group-hover:bg-amber-600 text-amber-700 group-hover:text-white flex items-center justify-center transition-all duration-200 shadow-xs">
                  {uploadingType === "video" ? (
                    <Loader2 className="w-5 h-5 animate-spin" />
                  ) : (
                    <Video className="w-5 h-5" />
                  )}
                </div>
                <span className="text-[11px] font-mono text-ink-muted group-hover:text-amber-700 font-semibold">
                  .MP4
                </span>
              </div>
              <h3 className="font-serif font-semibold text-lg text-ink mb-1 group-hover:text-amber-700 transition-colors">
                Video Presentation
              </h3>
              <p className="text-xs text-ink-muted leading-relaxed mb-4">
                Understands both what&apos;s shown and what&apos;s said — ask about either.
              </p>
            </div>

            <div className="pt-3 border-t border-cotton flex items-center justify-between text-xs font-medium text-amber-700">
              <span className="inline-flex items-center">
                <Upload className="w-3.5 h-3.5 mr-1" />
                {uploadingType === "video" ? "Uploading..." : "Upload Video (.mp4)"}
              </span>
              <span className="font-mono text-[11px] text-ink-muted group-hover:text-amber-700">
                Max 200MB
              </span>
            </div>
          </div>
        </div>

        {/* Recent Documents Quick Picks - Stitch Component Design */}
        {recentDocuments.length > 0 && (
          <div className="bg-white border border-fog rounded-md p-6 shadow-xs">
            <div className="flex items-center justify-between mb-4 border-b border-cotton pb-3">
              <div>
                <h4 className="font-serif font-semibold text-base text-ink">
                  Recent Documents in Library
                </h4>
                <p className="font-sans text-xs text-ink-muted mt-0.5">
                  Select an existing document to resume citation-grounded inquiry.
                </p>
              </div>
              <span className="font-mono text-[11px] text-ink-muted bg-cotton px-2 py-0.5 rounded border border-fog">
                {recentDocuments.length > 4 && !showAll
                  ? `Showing 4 of ${recentDocuments.length}`
                  : `${recentDocuments.length} Total`}
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              {(showAll ? recentDocuments : recentDocuments.slice(0, 4)).map((doc, idx) => {
                const m =
                  doc.modality?.toLowerCase() ||
                  (doc.filename.toLowerCase().endsWith(".mp4")
                    ? "video"
                    : doc.filename.toLowerCase().match(/\.(mp3|wav|m4a)$/)
                    ? "audio"
                    : "pdf");
                const isPdf = m === "pdf";
                const isAudio = m === "audio";
                const isVideo = m === "video";
                const ext = isVideo ? "MP4" : isAudio ? "AUDIO" : "PDF";

                return (
                  <div
                    key={doc.id}
                    onClick={() => onSelectDocument(doc)}
                    className="bg-white border border-fog hover:border-lens-teal rounded-sm p-4 flex flex-col justify-between group relative overflow-hidden transition-all duration-200 cursor-pointer shadow-2xs hover:shadow-md hover:bg-cotton/60 active:scale-[0.99] text-left"
                  >
                    <div>
                      <div className="flex justify-between items-start mb-2.5">
                        <span className="font-mono text-[11px] font-semibold text-citation-gold uppercase tracking-wider">
                          DOC-{idx + 1 < 10 ? `0${idx + 1}` : idx + 1} • .{ext}
                        </span>

                        {/* Stitch Status Indicator Pill */}
                        {doc.status === "processing" || doc.status === "uploaded" ? (
                          <div
                            title="Analyzing & Ingesting — processing is actively running in the background. If processing is taking a bit longer than usual, content indexing is finalizing."
                            className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-cotton border border-fog text-ink/70 shrink-0"
                          >
                            <Loader2 className="w-3 h-3 animate-spin text-lens-teal" />
                            <span className="font-mono text-[10px] uppercase font-medium tracking-wider text-lens-teal">
                              Analyzing...
                            </span>
                          </div>
                        ) : doc.status === "failed" ? (
                          <div
                            title={doc.error_details && doc.error_details.length > 0 ? `Ingestion Failed:\n${doc.error_details.map(formatUserFacingError).join("\n")}` : "Ingestion Failed"}
                            className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[#FEE2E2] text-status-failed border border-[#FECACA] shrink-0"
                          >
                            <AlertCircle className="w-3 h-3 text-status-failed" />
                            <span className="font-mono text-[10px] uppercase font-medium tracking-wider text-status-failed">
                              Failed
                            </span>
                          </div>
                        ) : doc.status === "partial" ? (
                          <div
                            title={doc.error_details && doc.error_details.length > 0 ? `Partial Ingestion:\n${doc.error_details.map(formatUserFacingError).join("\n")}` : "Partial Ingestion (Warning)"}
                            className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[#FEF3C7] text-[#B45309] border border-[#FDE68A] shrink-0"
                          >
                            <AlertTriangle className="w-3 h-3 text-[#B45309]" />
                            <span className="font-mono text-[10px] uppercase font-medium tracking-wider text-[#B45309]">
                              Partial
                            </span>
                          </div>
                        ) : (
                          <div className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[#E0F2F1] text-lens-teal border border-[#B2DFDB] shrink-0">
                            <CheckCircle2 className="w-3 h-3 text-lens-teal" />
                            <span className="font-mono text-[10px] uppercase font-medium tracking-wider text-lens-teal">
                              Ready
                            </span>
                          </div>
                        )}
                      </div>

                      <h5 className="font-serif text-sm md:text-[15px] font-semibold text-ink leading-snug group-hover:text-lens-teal transition-colors line-clamp-1 mb-1">
                        {doc.filename}
                      </h5>
                      <p className="font-sans text-xs text-ink-muted line-clamp-2 leading-relaxed">
                        {isPdf
                          ? "Reads the full document, including tables, charts, and figures."
                          : isAudio
                          ? "Ask questions about what was said — every answer points to the exact moment in the recording."
                          : isVideo
                          ? "Understands both what's shown and what's said — ask about either."
                          : "Multimodal document indexed and ready for question answering."}
                      </p>
                    </div>

                    <div className="mt-3.5 pt-2.5 border-t border-cotton flex items-center justify-between text-[11px] font-mono text-ink-muted">
                      <span>{doc.created_at ? new Date(doc.created_at).toLocaleDateString(undefined, { month: "short", day: "numeric" }) : "Active"}</span>
                      <span className="inline-flex items-center gap-1 text-lens-teal font-medium group-hover:translate-x-0.5 transition-transform">
                        Open <ArrowRight className="w-3 h-3" />
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Scalable View All / Show Fewer Expand Action */}
            {recentDocuments.length > 4 && (
              <div className="mt-4 pt-3.5 border-t border-cotton flex justify-center">
                <button
                  type="button"
                  onClick={() => setShowAll(!showAll)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-sm bg-cotton hover:bg-lens-teal-light text-lens-teal border border-fog hover:border-lens-teal font-sans text-xs font-medium transition-all cursor-pointer shadow-2xs"
                >
                  {showAll ? (
                    <>
                      Show Fewer <ChevronUp className="w-3.5 h-3.5" />
                    </>
                  ) : (
                    <>
                      View All ({recentDocuments.length}) Documents <ChevronDown className="w-3.5 h-3.5" />
                    </>
                  )}
                </button>
              </div>
            )}
          </div>
        )}
      </div>

      <div className="text-center pt-6 pb-2">
        <p className="font-mono text-[10px] uppercase tracking-wider text-ink-faint">
          VisiDoc Multi-Vector Retrieval • Grounded on Gemini 3.1 Flash Lite
        </p>
      </div>
    </div>
  );
}
