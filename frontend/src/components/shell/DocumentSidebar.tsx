"use client";

import React, { useState } from "react";

import {
  FileText,
  Volume2,
  Video,
  Plus,
  Trash2,
  Pencil,
  RotateCw,
  Search,
  CheckCircle2,
  AlertCircle,
  AlertTriangle,
  Loader2,
  RefreshCw,
  FolderOpen,
  Sparkles,
} from "lucide-react";
import { DocumentItem } from "@/lib/api";

interface DocumentSidebarProps {
  documents: DocumentItem[];
  activeDocId: string | null;
  selectedDocIds?: string[];
  onToggleSelectDoc?: (docId: string) => void;
  onStartComparison?: (selectedDocs: DocumentItem[]) => void;
  onClearSelection?: () => void;
  isComparisonMode?: boolean;
  onSelectDoc: (doc: DocumentItem) => void;
  onNewDocClick: () => void;
  onDeleteDoc: (doc: DocumentItem) => void;
  onRenameDoc?: (docId: string, newFilename: string) => Promise<void>;
  onRetryDoc: (docId: string) => void;
  retryingDocId: string | null;
  loadingDocs: boolean;
  onRefreshDocs: () => void;
  isOpen: boolean;
  onCloseMobile: () => void;
  onUploadFile?: (file: File, modalityType: string) => Promise<void>;
  isUploading?: boolean;
}

export function DocumentSidebar({
  documents,
  activeDocId,
  selectedDocIds = [],
  onToggleSelectDoc,
  onStartComparison,
  onClearSelection,
  isComparisonMode = false,
  onSelectDoc,
  onNewDocClick,
  onDeleteDoc,
  onRenameDoc,
  onRetryDoc,
  retryingDocId,
  loadingDocs,
  onRefreshDocs,
  isOpen,
  onCloseMobile,
  onUploadFile,
  isUploading,
}: DocumentSidebarProps) {
  const [searchQuery, setSearchQuery] = useState("");
  const [isDropdownOpen, setIsDropdownOpen] = useState(false);
  const [editingDocId, setEditingDocId] = useState<string | null>(null);
  const [editValue, setEditValue] = useState("");
  const [editingExt, setEditingExt] = useState("");
  const [isRenaming, setIsRenaming] = useState(false);

  const handleStartEditing = (e: React.SyntheticEvent, doc: DocumentItem) => {
    e.stopPropagation();
    e.preventDefault();
    setEditingDocId(doc.id);
    const lastDotIdx = doc.filename.lastIndexOf(".");
    if (lastDotIdx > 0) {
      setEditValue(doc.filename.slice(0, lastDotIdx));
      setEditingExt(doc.filename.slice(lastDotIdx));
    } else {
      setEditValue(doc.filename);
      const defaultExt = doc.modality === "video" ? ".mp4" : doc.modality === "audio" ? ".mp3" : ".pdf";
      setEditingExt(defaultExt);
    }
  };

  // Reset editing and dropdown states when the sidebar is collapsed/closed
  React.useEffect(() => {
    if (!isOpen) {
      setEditingDocId(null);
      setEditValue("");
      setEditingExt("");
      setIsDropdownOpen(false);
    }
  }, [isOpen]);

  const handleSaveRename = async (docId: string) => {
    const trimmed = editValue.trim();
    if (!trimmed || isRenaming) {
      setEditingDocId(null);
      return;
    }
    const fullFilename = editingExt ? `${trimmed}${editingExt}` : trimmed;
    const currentDoc = documents.find((d) => d.id === docId);
    if (currentDoc && currentDoc.filename === fullFilename) {
      setEditingDocId(null);
      return;
    }
    setIsRenaming(true);
    try {
      if (onRenameDoc) {
        await onRenameDoc(docId, fullFilename);
      }
    } catch (err) {
      console.error("Rename failed", err);
    } finally {
      setIsRenaming(false);
      setEditingDocId(null);
    }
  };

  const handleCancelEditing = () => {
    setEditingDocId(null);
    setEditValue("");
    setEditingExt("");
  };

  const fileInputRefPdf = React.useRef<HTMLInputElement>(null);
  const fileInputRefAudio = React.useRef<HTMLInputElement>(null);
  const fileInputRefVideo = React.useRef<HTMLInputElement>(null);

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>, type: string) => {
    const file = e.target.files?.[0];
    if (file && onUploadFile) {
      onUploadFile(file, type);
      onCloseMobile();
    }
    e.target.value = "";
    setIsDropdownOpen(false);
  };

  const filteredDocs = documents.filter((d) =>
    d.filename.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const getModalityIcon = (doc: DocumentItem) => {
    const m = doc.modality?.toLowerCase();
    if (m === "video" || (!m && doc.filename.toLowerCase().endsWith(".mp4"))) {
      return <Video className="w-3.5 h-3.5 text-amber-600 shrink-0" />;
    }
    if (m === "audio" || (!m && doc.filename.toLowerCase().match(/\.(mp3|wav|m4a)$/))) {
      return <Volume2 className="w-3.5 h-3.5 text-purple-600 shrink-0" />;
    }
    return <FileText className="w-3.5 h-3.5 text-blue-600 shrink-0" />;
  };

  const getStatusIndicator = (status: string, docId: string, errorDetails?: string[] | null) => {
    if (retryingDocId === docId || status === "processing" || status === "uploaded") {
      return (
        <span
          title="Analyzing & Ingesting — processing is actively running in the background. If processing is taking a bit longer than usual, content indexing is finalizing."
          className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-full bg-cotton border border-fog text-lens-teal shrink-0"
        >
          <Loader2 className="w-2.5 h-2.5 animate-spin shrink-0" />
          <span className="font-mono text-[9px] uppercase tracking-wider font-semibold">
            Analyzing
          </span>
        </span>
      );
    }
    if (status === "failed") {
      return (
        <span
          title={errorDetails && errorDetails.length > 0 ? `Ingestion Failed:\n${errorDetails.join("\n")}` : "Ingestion Failed"}
          className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-full bg-[#FEE2E2] text-status-failed border border-[#FECACA] shrink-0"
        >
          <AlertCircle className="w-2.5 h-2.5 shrink-0" />
          <span className="font-mono text-[9px] uppercase tracking-wider font-semibold">
            Failed
          </span>
        </span>
      );
    }
    if (status === "partial") {
      return (
        <span
          title={errorDetails && errorDetails.length > 0 ? `Partial Ingestion:\n${errorDetails.join("\n")}` : "Partial Ingestion (Warning)"}
          className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-full bg-[#FEF3C7] text-[#B45309] border border-[#FDE68A] shrink-0"
        >
          <AlertTriangle className="w-2.5 h-2.5 shrink-0 text-[#B45309]" />
          <span className="font-mono text-[9px] uppercase tracking-wider font-semibold">
            Partial
          </span>
        </span>
      );
    }
    return (
      <span
        title="Ready for Q&A"
        className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-full bg-[#E0F2F1] text-lens-teal border border-[#B2DFDB] shrink-0"
      >
        <CheckCircle2 className="w-2.5 h-2.5 shrink-0" />
        <span className="font-mono text-[9px] uppercase tracking-wider font-semibold">
          Ready
        </span>
      </span>
    );
  };

  if (!isOpen) return null;

  return (
    <>
      {/* Hidden File Inputs for Direct Modality Pickers */}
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

      {/* Mobile Backdrop */}
      <div
        onClick={onCloseMobile}
        className="fixed inset-0 bg-black/30 z-30 lg:hidden backdrop-blur-2xs"
      />

      {/* Sidebar Container */}
      <aside className="fixed lg:relative inset-y-0 left-0 z-40 w-72 md:w-80 bg-white border-r border-fog flex flex-col h-full shrink-0 shadow-lg lg:shadow-none transition-all duration-200">
        {/* Sidebar Header & New Document Dropdown Button */}
        <div className="p-3.5 border-b border-fog bg-cotton flex flex-col gap-2.5 relative">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <FolderOpen className="w-4 h-4 text-lens-teal" />
              <span className="font-serif font-semibold text-sm text-ink">
                Document Library
              </span>
              <span className="font-mono text-[11px] text-ink-muted">
                ({documents.length})
              </span>
            </div>

            <button
              onClick={onRefreshDocs}
              title="Refresh Library"
              className="p-1 text-ink-muted hover:text-lens-teal hover:bg-white rounded transition-colors cursor-pointer"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loadingDocs ? "animate-spin text-lens-teal" : ""}`} />
            </button>
          </div>

          {/* New Document Button with Menu */}
          <div className="relative">
            <button
              onClick={() => setIsDropdownOpen((prev) => !prev)}
              disabled={isUploading}
              className="w-full flex items-center justify-between py-2 px-3 bg-lens-teal hover:bg-lens-teal-dark disabled:opacity-75 text-white rounded text-xs font-medium transition-all shadow-xs cursor-pointer active:scale-[0.98]"
            >
              <div className="flex items-center gap-1.5">
                {isUploading && (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                )}
                <span>{isUploading ? "Uploading..." : "New Document"}</span>
              </div>
              <span className="text-[10px] opacity-75 font-mono">▼</span>
            </button>

            {/* Dropdown Menu */}
            {isDropdownOpen && (
              <>
                <div
                  onClick={() => setIsDropdownOpen(false)}
                  className="fixed inset-0 z-10 cursor-default"
                />
                <div className="absolute top-full left-0 right-0 mt-1.5 bg-white border border-fog rounded-md shadow-xl z-20 p-1.5 flex flex-col gap-0.5 animate-in fade-in zoom-in-95 duration-100">
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      fileInputRefPdf.current?.click();
                      setIsDropdownOpen(false);
                    }}
                    className="w-full flex items-center gap-2.5 px-2.5 py-2 text-left hover:bg-cotton rounded text-xs text-ink transition-colors cursor-pointer"
                  >
                    <FileText className="w-4 h-4 text-blue-600 shrink-0" />
                    <div className="flex-1">
                      <span className="font-medium block">PDF Document</span>
                      <span className="font-mono text-[10px] text-ink-muted">.pdf (Max 50MB)</span>
                    </div>
                  </button>

                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      fileInputRefAudio.current?.click();
                      setIsDropdownOpen(false);
                    }}
                    className="w-full flex items-center gap-2.5 px-2.5 py-2 text-left hover:bg-cotton rounded text-xs text-ink transition-colors cursor-pointer"
                  >
                    <Volume2 className="w-4 h-4 text-purple-600 shrink-0" />
                    <div className="flex-1">
                      <span className="font-medium block">Audio Recording</span>
                      <span className="font-mono text-[10px] text-ink-muted">.mp3, .wav (Max 100MB)</span>
                    </div>
                  </button>

                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      fileInputRefVideo.current?.click();
                      setIsDropdownOpen(false);
                    }}
                    className="w-full flex items-center gap-2.5 px-2.5 py-2 text-left hover:bg-cotton rounded text-xs text-ink transition-colors cursor-pointer"
                  >
                    <Video className="w-4 h-4 text-amber-600 shrink-0" />
                    <div className="flex-1">
                      <span className="font-medium block">Video Presentation</span>
                      <span className="font-mono text-[10px] text-ink-muted">.mp4 (Max 200MB)</span>
                    </div>
                  </button>

                  <div className="h-px bg-fog my-1" />

                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      onNewDocClick();
                      onCloseMobile();
                      setIsDropdownOpen(false);
                    }}
                    className="w-full flex items-center gap-2 px-2.5 py-1.5 text-left hover:bg-cotton rounded text-[11px] text-ink-muted hover:text-lens-teal transition-colors cursor-pointer"
                  >
                    <Sparkles className="w-3.5 h-3.5 text-citation-gold shrink-0" />
                    <span>Open Studio Overview</span>
                  </button>
                </div>
              </>
            )}
          </div>
        </div>

        {/* Comparison Mode & Attribution Note */}
        {(selectedDocIds.length >= 2 || isComparisonMode) ? (
          <div className="px-3.5 py-2 bg-cotton-subtle border-b border-fog flex flex-col gap-0.5 shrink-0">
            <div className="flex items-center justify-between">
              <span className="font-mono text-[10px] uppercase tracking-wider font-semibold text-lens-teal flex items-center gap-1.5">
                <Sparkles className="w-3 h-3 text-citation-gold" />
                Compare Mode Active
              </span>
              <span className="font-mono text-[10px] text-ink-muted">
                {selectedDocIds.length} / 4 Selected
              </span>
            </div>
            <p className="font-sans text-[11px] text-ink-muted leading-tight">
              Comparing multiple documents? Each answer is clearly attributed to its source.
            </p>
          </div>
        ) : documents.length > 1 && onToggleSelectDoc ? (
          <div className="px-3.5 py-1.5 border-b border-fog bg-white/40 shrink-0">
            <p className="font-sans text-[11px] text-ink-muted leading-tight">
              Comparing multiple documents? Each answer is clearly attributed to its source.
            </p>
          </div>
        ) : null}

        {/* Search Filter */}
        {documents.length > 3 && (
          <div className="px-3 py-2 border-b border-fog bg-white">
            <div className="flex items-center gap-1.5 px-2 py-1 bg-cotton rounded border border-fog focus-within:border-lens-teal">
              <Search className="w-3 h-3 text-ink-faint shrink-0" />
              <input
                type="text"
                placeholder="Filter documents..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full bg-transparent border-none text-xs font-sans text-ink placeholder:text-ink-faint focus:outline-none"
              />
            </div>
          </div>
        )}

        {/* Document List */}
        <div className="flex-1 overflow-y-auto p-2 space-y-1">
          {loadingDocs && documents.length === 0 ? (
            <div className="py-12 text-center text-xs font-mono text-ink-muted">
              <Loader2 className="w-5 h-5 animate-spin mx-auto mb-2 text-lens-teal" />
              Loading library...
            </div>
          ) : filteredDocs.length === 0 ? (
            <div className="py-10 px-4 text-center">
              <Sparkles className="w-5 h-5 text-citation-gold mx-auto mb-2 opacity-60" />
              <p className="font-serif text-xs font-semibold text-ink">
                {searchQuery ? "No matches found" : "No documents yet"}
              </p>
              <p className="font-sans text-[11px] text-ink-muted mt-1">
                {searchQuery
                  ? "Try a different search term."
                  : "Upload your first research paper or audio recording to get started."}
              </p>
            </div>
          ) : (
            filteredDocs.map((doc) => {
              const isActive = activeDocId === doc.id;
              const isRetrying = retryingDocId === doc.id;
              const selectedIdx = selectedDocIds.indexOf(doc.id);
              const isSelected = selectedIdx !== -1;
              const isQueryable = doc.status === "ready" || doc.status === "partial";

              // Color-coded tints for comparison documents
              const selectionStyle = isSelected
                ? selectedIdx === 0
                  ? "bg-lens-teal-light/70 border-l-2 border-lens-teal text-ink font-medium"
                  : selectedIdx === 1
                  ? "bg-citation-gold-light/80 border-l-2 border-citation-gold text-ink font-medium"
                  : selectedIdx === 2
                  ? "bg-purple-50/80 border-l-2 border-purple-500 text-ink font-medium"
                  : "bg-amber-50/80 border-l-2 border-amber-500 text-ink font-medium"
                : isActive
                ? "bg-cotton border-l-2 border-lens-teal text-ink font-medium"
                : "hover:bg-cotton-subtle text-ink-muted hover:text-ink border-l-2 border-transparent";

              const docBadgeLetters = ["Doc A", "Doc B", "Doc C", "Doc D"];

              return (
                <div
                  key={doc.id}
                  onClick={() => {
                    if (editingDocId === doc.id) return;
                    onSelectDoc(doc);
                    onCloseMobile();
                  }}
                  className={`group relative flex items-center justify-between py-2.5 px-3 min-h-[46px] rounded text-xs transition-all cursor-pointer ${selectionStyle}`}
                >
                  {/* Selection Checkbox for Comparison with 40px touch hit area */}
                  {isQueryable && onToggleSelectDoc && (
                    <div
                      onClick={(e) => {
                        e.stopPropagation();
                        onToggleSelectDoc(doc.id);
                      }}
                      className="mr-2.5 shrink-0 cursor-pointer flex items-center gap-1.5 p-2 -my-2 -ml-1 rounded hover:bg-black/5 transition-colors"
                      title={isSelected ? "Deselect from comparison" : "Select for comparison (Max 4)"}
                    >
                      <input
                        type="checkbox"
                        checked={isSelected}
                        onChange={() => {}}
                        className={`w-4 h-4 rounded border-fog cursor-pointer ${
                          selectedIdx === 1 ? "accent-citation-gold text-citation-gold" : "accent-lens-teal text-lens-teal"
                        }`}
                      />
                      {isSelected && (
                        <span
                          className={`font-mono text-[9px] font-bold px-1.5 py-0.5 rounded border uppercase tracking-wider ${
                            selectedIdx === 0
                              ? "bg-lens-teal/10 text-lens-teal border-lens-teal/30"
                              : selectedIdx === 1
                              ? "bg-citation-gold/15 text-citation-gold border-citation-gold/40"
                              : selectedIdx === 2
                              ? "bg-purple-100 text-purple-700 border-purple-300"
                              : "bg-amber-100 text-amber-800 border-amber-300"
                          }`}
                        >
                          {docBadgeLetters[selectedIdx] || `Doc ${selectedIdx + 1}`}
                        </span>
                      )}
                    </div>
                  )}

                  {editingDocId === doc.id ? (
                    <div
                      className="flex items-center gap-1.5 flex-1 min-w-0 pr-1"
                      onClick={(e) => {
                        e.stopPropagation();
                        e.preventDefault();
                      }}
                      onPointerDown={(e) => e.stopPropagation()}
                      onTouchStart={(e) => e.stopPropagation()}
                    >
                      {getModalityIcon(doc)}
                      <div className="flex items-center flex-1 min-w-0 bg-white border border-lens-teal rounded px-1.5 py-0.5 shadow-xs">
                        <input
                          type="text"
                          value={editValue}
                          onChange={(e) => setEditValue(e.target.value)}
                          onClick={(e) => {
                            e.stopPropagation();
                          }}
                          onFocus={(e) => {
                            e.stopPropagation();
                          }}
                          onPointerDown={(e) => e.stopPropagation()}
                          onTouchStart={(e) => e.stopPropagation()}
                          onKeyDown={(e) => {
                            if (e.key === "Enter") {
                              e.preventDefault();
                              handleSaveRename(doc.id);
                            } else if (e.key === "Escape") {
                              e.preventDefault();
                              handleCancelEditing();
                            }
                          }}
                          onBlur={() => handleSaveRename(doc.id)}
                          disabled={isRenaming}
                          autoFocus
                          className="flex-1 min-w-0 bg-transparent text-ink font-sans text-xs outline-none"
                        />
                        {editingExt && (
                          <span className="font-mono text-[10px] text-ink-muted bg-cotton px-1 py-0.2 rounded border border-fog/60 shrink-0 select-none ml-1">
                            {editingExt}
                          </span>
                        )}
                      </div>
                      {isRenaming && <Loader2 className="w-3 h-3 animate-spin text-lens-teal shrink-0" />}
                    </div>
                  ) : (
                    <div className="flex items-center gap-2 min-w-0 pr-2 flex-1">
                      {getModalityIcon(doc)}
                      <div className="min-w-0 flex-1">
                        <span className="block truncate font-sans text-xs text-ink">
                          {doc.filename}
                        </span>
                        <span
                          className={`block font-mono text-[10px] ${
                            doc.status === "ready"
                              ? "text-ink-faint"
                              : doc.status === "partial"
                              ? "text-[#B45309] font-medium"
                              : doc.status === "failed"
                              ? "text-status-failed font-medium"
                              : "text-lens-teal font-medium"
                          }`}
                        >
                          {doc.status === "ready"
                            ? "Ready for Q&A"
                            : doc.status === "partial"
                            ? "Partial Ingestion (Warning)"
                            : doc.status === "failed"
                            ? "Ingestion Failed"
                            : "Analyzing..."}
                        </span>
                      </div>
                    </div>
                  )}

                  {/* Actions & Status Indicator */}
                  <div className="flex items-center gap-0.5 lg:gap-1.5 shrink-0">
                    {getStatusIndicator(doc.status, doc.id, doc.error_details)}

                    {/* Retry Button if Failed or Partial */}
                    {(doc.status === "failed" || doc.status === "partial") && (
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          e.preventDefault();
                          onRetryDoc(doc.id);
                        }}
                        onPointerDown={(e) => e.stopPropagation()}
                        onTouchStart={(e) => e.stopPropagation()}
                        disabled={isRetrying}
                        title={doc.status === "partial" ? "Retry Full Ingestion" : "Retry Ingestion"}
                        className="min-w-[44px] min-h-[44px] lg:min-w-0 lg:min-h-0 p-2 lg:p-1 flex items-center justify-center text-amber-600 hover:text-amber-800 hover:bg-amber-100 rounded transition-colors cursor-pointer active:scale-95"
                      >
                        <RotateCw className={`w-3.5 h-3.5 lg:w-3 lg:h-3 ${isRetrying ? "animate-spin" : ""}`} />
                      </button>
                    )}

                    {/* Rename Action Button - 44px min touch target on mobile, hover-revealed on desktop */}
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        e.preventDefault();
                        handleStartEditing(e, doc);
                      }}
                      onPointerDown={(e) => e.stopPropagation()}
                      onTouchStart={(e) => e.stopPropagation()}
                      title="Rename document"
                      className="min-w-[44px] min-h-[44px] lg:min-w-0 lg:min-h-0 p-2 lg:p-1 flex items-center justify-center text-ink-muted lg:text-ink-faint hover:text-lens-teal hover:bg-lens-teal-light rounded transition-colors opacity-100 lg:opacity-0 lg:group-hover:opacity-100 lg:focus:opacity-100 focus:opacity-100 cursor-pointer active:scale-95"
                    >
                      <Pencil className="w-3.5 h-3.5 lg:w-3 lg:h-3" />
                    </button>

                    {/* Delete Action Button - 44px min touch target on mobile, hover-revealed on desktop */}
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        e.preventDefault();
                        onDeleteDoc(doc);
                      }}
                      onPointerDown={(e) => e.stopPropagation()}
                      onTouchStart={(e) => e.stopPropagation()}
                      title="Delete document"
                      className="min-w-[44px] min-h-[44px] lg:min-w-0 lg:min-h-0 p-2 lg:p-1 flex items-center justify-center text-ink-muted lg:text-ink-faint hover:text-status-failed hover:bg-red-50 rounded transition-colors opacity-100 lg:opacity-0 lg:group-hover:opacity-100 lg:focus:opacity-100 focus:opacity-100 cursor-pointer active:scale-95"
                    >
                      <Trash2 className="w-3.5 h-3.5 lg:w-3 lg:h-3" />
                    </button>
                  </div>
                </div>
              );
            })
          )}
        </div>

        {/* Sticky Comparison Action Bar */}
        {selectedDocIds.length >= 2 && onStartComparison && (
          <div className="p-3 border-t border-fog bg-cotton flex flex-col gap-2 shadow-lg animate-in slide-in-from-bottom-2 duration-150">
            <div className="flex items-center justify-between text-xs font-mono">
              <span className="font-semibold text-ink flex items-center gap-1.5">
                <Sparkles className="w-3.5 h-3.5 text-citation-gold" />
                {selectedDocIds.length} / 4 Selected
              </span>
              {onClearSelection && (
                <button
                  onClick={onClearSelection}
                  className="text-ink-muted hover:text-ink text-[11px] underline cursor-pointer"
                >
                  Clear
                </button>
              )}
            </div>

            <button
              onClick={() => {
                const chosenDocs = documents.filter((d) => selectedDocIds.includes(d.id));
                onStartComparison(chosenDocs);
                onCloseMobile();
              }}
              className="w-full py-2.5 px-3 min-h-[42px] bg-lens-teal hover:bg-lens-teal-dark text-white rounded text-xs font-medium transition-all shadow-xs flex items-center justify-center gap-1.5 cursor-pointer active:scale-98"
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span>Compare Selected ({selectedDocIds.length})</span>
            </button>

            {selectedDocIds.length >= 3 && (
              <p className="font-mono text-[10px] text-ink-muted text-center pt-0.5 leading-tight">
                Context budget: ~{Math.max(2, Math.floor(8 / selectedDocIds.length))} chunks/doc
              </p>
            )}
          </div>
        )}
      </aside>
    </>
  );
}
