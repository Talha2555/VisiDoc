"use client";

import React, { useRef } from "react";

import {
  FileText,
  Volume2,
  Video,
  Upload,
  Loader2,
  CheckCircle2,
  AlertCircle,
  Sparkles,
  ArrowRight,
} from "lucide-react";
import { DocumentItem } from "@/lib/api";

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
        accept=".mp3,.wav"
        className="hidden"
        onChange={(e) => handleInputChange(e, "audio")}
      />
      <input
        type="file"
        ref={fileInputRefVideo}
        accept=".mp4"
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
          <h1 className="font-serif text-3xl md:text-4xl font-bold text-ink tracking-tight mb-2.5">
            Welcome to VisiDoc
          </h1>
          <p className="text-sm text-ink-muted max-w-xl mx-auto leading-relaxed">
            Select a document from your library on the left, or upload a new research paper, audio recording, or video lecture below to begin citation-grounded inquiry.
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
                PDF Research Paper
              </h3>
              <p className="text-xs text-ink-muted leading-relaxed mb-4">
                Full-text extraction, OCR text parsing, and Gemini Vision figure and diagram summaries.
              </p>
            </div>

            <div className="pt-3 border-t border-cotton flex items-center justify-between text-xs font-medium text-lens-teal">
              <span className="inline-flex items-center">
                <Upload className="w-3.5 h-3.5 mr-1" />
                {uploadingType === "pdf" ? "Uploading..." : "Upload Paper (.pdf)"}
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
                Whisper speech-to-text transcription with timestamped citations and vector indexing.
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
                Keyframe visual extraction aligned with audio transcription for multimodal video Q&A.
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

        {/* Recent Documents Quick Picks */}
        {recentDocuments.length > 0 && (
          <div className="bg-white border border-fog rounded-md p-5 shadow-xs">
            <h4 className="font-serif font-semibold text-sm text-ink mb-3">
              Recent Documents in Library
            </h4>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              {recentDocuments.slice(0, 4).map((doc) => (
                <button
                  key={doc.id}
                  onClick={() => onSelectDocument(doc)}
                  className="flex items-center justify-between p-3 rounded bg-cotton hover:bg-lens-teal-light border border-fog hover:border-lens-teal transition-all text-left group cursor-pointer"
                >
                  <div className="min-w-0 pr-2">
                    <span className="block font-sans text-xs text-ink font-medium truncate group-hover:text-lens-teal">
                      {doc.filename}
                    </span>
                    <span className="block font-mono text-[10px] text-ink-faint">
                      Status: {doc.status}
                    </span>
                  </div>
                  <ArrowRight className="w-4 h-4 text-ink-faint group-hover:text-lens-teal group-hover:translate-x-0.5 transition-all shrink-0" />
                </button>
              ))}
            </div>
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
