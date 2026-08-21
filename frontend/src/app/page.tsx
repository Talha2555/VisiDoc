"use client";

import React, { useState, useEffect, useRef, useCallback } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { api, DocumentItem } from "@/lib/api";
import {
  FileText,
  Volume2,
  Video,
  Upload,
  MessageSquare,
  RefreshCw,
  LogOut,
  Sparkles,
  CheckCircle2,
  AlertCircle,
  Clock,
  Loader2,
  FolderOpen,
  Trash2,
  X,
  RotateCw,
} from "lucide-react";

export default function DashboardPage() {
  const router = useRouter();
  const { user, logout, loading: authLoading } = useAuth();
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [loadingDocs, setLoadingDocs] = useState(true);
  const [uploadingType, setUploadingType] = useState<string | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadSuccess, setUploadSuccess] = useState<string | null>(null);
  const [docToDelete, setDocToDelete] = useState<DocumentItem | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const [retryingDocId, setRetryingDocId] = useState<string | null>(null);



  const fileInputRefPdf = useRef<HTMLInputElement>(null);
  const fileInputRefAudio = useRef<HTMLInputElement>(null);
  const fileInputRefVideo = useRef<HTMLInputElement>(null);

  // Fetch document catalog
  const fetchDocuments = useCallback(async () => {
    setLoadingDocs(true);
    try {
      const list = await api.listDocuments();
      setDocuments(list);
    } catch (err: unknown) {
      console.error("Failed to fetch documents:", err);
    } finally {
      setLoadingDocs(false);
    }
  }, []);

  useEffect(() => {
    if (user) {
      fetchDocuments();
    }
  }, [user, fetchDocuments]);

  // Polling logic: Poll every 2.5s if any document is "processing" or "uploaded"
  useEffect(() => {
    const hasActiveProcessing = documents.some(
      (d) => d.status === "processing" || d.status === "uploaded"
    );

    if (!hasActiveProcessing) return;

    const interval = setInterval(() => {
      fetchDocuments();
    }, 2500);

    return () => clearInterval(interval);
  }, [documents, fetchDocuments]);

  const handleRetryDocument = async (documentId: string) => {
    setRetryingDocId(documentId);
    setUploadError(null);
    try {
      await api.retryDocumentProcessing(documentId);
      setUploadSuccess("Re-initiated document ingestion and vectorization.");
      await fetchDocuments();
      setTimeout(() => setUploadSuccess(null), 5000);
    } catch (err: unknown) {
      if (err instanceof Error) {
        setUploadError(err.message);
      } else {
        setUploadError("Failed to retry document processing.");
      }
    } finally {
      setRetryingDocId(null);
    }
  };

  const handleFileUpload = async (file: File, modalityType: string) => {
    setUploadingType(modalityType);
    setUploadError(null);
    setUploadSuccess(null);

    try {
      const res = await api.uploadFile(file);
      setUploadSuccess(`"${file.name}" uploaded successfully. Ingestion in progress...`);
      // Immediately refresh catalog to show new analyzing record
      await fetchDocuments();
      setTimeout(() => setUploadSuccess(null), 6000);
    } catch (err: unknown) {
      if (err instanceof Error) {
        setUploadError(err.message);
      } else {
        setUploadError("Failed to upload document.");
      }
    } finally {
      setUploadingType(null);
    }
  };

  const handleDeleteConfirmed = async () => {
    if (!docToDelete) return;
    setIsDeleting(true);
    try {
      await api.deleteDocument(docToDelete.id);
      setUploadSuccess(`"${docToDelete.filename}" and all associated vectors were successfully deleted.`);
      setDocToDelete(null);
      await fetchDocuments();
      setTimeout(() => setUploadSuccess(null), 5000);
    } catch (err: unknown) {
      if (err instanceof Error) {
        setUploadError(err.message);
      } else {
        setUploadError("Failed to delete document.");
      }
    } finally {
      setIsDeleting(false);
    }
  };


  const onFileInputChange = (
    e: React.ChangeEvent<HTMLInputElement>,
    modalityType: string
  ) => {
    const file = e.target.files?.[0];
    if (file) {
      handleFileUpload(file, modalityType);
    }
    // reset input value so re-uploading same file name triggers onChange
    e.target.value = "";
  };


  if (authLoading) {
    return (
      <div className="min-h-screen bg-[#F5F6F8] flex items-center justify-center">
        <div className="flex items-center space-x-2 text-[#0F766E] font-mono text-sm">
          <Loader2 className="w-5 h-5 animate-spin" />
          <span>Validating Scholar Session...</span>
        </div>
      </div>
    );
  }

  const getModalityBadge = (filename: string) => {
    const ext = filename.split(".").pop()?.toLowerCase();
    if (ext === "pdf") {
      return (
        <span className="inline-flex items-center text-xs font-mono font-medium px-2 py-0.5 rounded bg-blue-50 text-blue-700 border border-blue-200">
          <FileText className="w-3 h-3 mr-1" />
          PDF Document
        </span>
      );
    }
    if (ext === "mp3" || ext === "wav") {
      return (
        <span className="inline-flex items-center text-xs font-mono font-medium px-2 py-0.5 rounded bg-purple-50 text-purple-700 border border-purple-200">
          <Volume2 className="w-3 h-3 mr-1" />
          Audio Stream
        </span>
      );
    }
    if (ext === "mp4") {
      return (
        <span className="inline-flex items-center text-xs font-mono font-medium px-2 py-0.5 rounded bg-amber-50 text-amber-700 border border-amber-200">
          <Video className="w-3 h-3 mr-1" />
          Video Session
        </span>
      );
    }
    return (
      <span className="inline-flex items-center text-xs font-mono font-medium px-2 py-0.5 rounded bg-gray-50 text-gray-700 border border-gray-200">
        File
      </span>
    );
  };

  const getStatusBadge = (status: string) => {
    if (status === "ready") {
      return (
        <span className="inline-flex items-center text-xs font-mono font-semibold px-2.5 py-1 rounded bg-[#DCFCE7] text-[#16A34A] border border-[#BBF7D0]">
          <CheckCircle2 className="w-3.5 h-3.5 mr-1" />
          Ready
        </span>
      );
    }
    if (status === "failed") {
      return (
        <span className="inline-flex items-center text-xs font-mono font-semibold px-2.5 py-1 rounded bg-[#FEE2E2] text-[#DC2626] border border-[#FECACA]">
          <AlertCircle className="w-3.5 h-3.5 mr-1" />
          Failed
        </span>
      );
    }
    // Processing / Uploaded
    return (
      <span className="inline-flex items-center text-xs font-mono font-semibold px-2.5 py-1 rounded bg-[#E6F5F4] text-[#0F766E] border border-[#A3FAEF] animate-pulse">
        <Loader2 className="w-3.5 h-3.5 mr-1 animate-spin" />
        Analyzing...
      </span>
    );
  };

  const formatDate = (dateStr: string | null) => {
    if (!dateStr) return "—";
    const d = new Date(dateStr);
    return d.toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  };

  return (
    <div className="min-h-screen bg-[#F5F6F8] flex flex-col">
      {/* Hidden File Inputs */}
      <input
        type="file"
        ref={fileInputRefPdf}
        accept=".pdf"
        className="hidden"
        onChange={(e) => onFileInputChange(e, "pdf")}
      />
      <input
        type="file"
        ref={fileInputRefAudio}
        accept=".mp3,.wav"
        className="hidden"
        onChange={(e) => onFileInputChange(e, "audio")}
      />
      <input
        type="file"
        ref={fileInputRefVideo}
        accept=".mp4"
        className="hidden"
        onChange={(e) => onFileInputChange(e, "video")}
      />

      {/* Top Navigation Bar */}
      <header className="bg-white border-b border-[#D9DEE7] sticky top-0 z-30 px-6 py-3.5 flex items-center justify-between shadow-xs">
        <div className="flex items-center space-x-3">
          <div className="w-8 h-8 rounded bg-[#0F766E] text-white flex items-center justify-center font-serif font-bold text-lg shadow-xs">
            V
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <span className="font-serif font-semibold text-lg text-[#1F2A44] tracking-tight">
                VisiDoc
              </span>
              <span className="text-[10px] font-mono uppercase px-1.5 py-0.5 rounded bg-[#FAF4EB] text-[#B8862E] border border-[#B8862E]/30 font-medium">
                Archival Scholar
              </span>
            </div>
            <p className="text-[11px] font-mono text-[#57657E] leading-none">
              Multimodal Research Workspace
            </p>
          </div>
        </div>

        <div className="flex items-center space-x-4">
          <div className="hidden sm:flex items-center space-x-2 text-xs font-mono text-[#1F2A44] bg-[#F5F6F8] px-3 py-1.5 rounded border border-[#D9DEE7]">
            <div className="w-2 h-2 rounded-full bg-[#16A34A]" />
            <span>{user?.email}</span>
          </div>

          <button
            onClick={logout}
            title="Sign Out"
            className="inline-flex items-center text-xs font-medium text-[#57657E] hover:text-[#DC2626] px-2.5 py-1.5 rounded border border-[#D9DEE7] hover:border-[#DC2626]/30 bg-white transition-colors cursor-pointer"
          >
            <LogOut className="w-3.5 h-3.5 mr-1" />
            <span className="hidden sm:inline">Logout</span>
          </button>
        </div>
      </header>

      {/* Main Workspace Body */}
      <main className="flex-1 max-w-6xl w-full mx-auto px-4 sm:px-6 py-8">
        {/* Editorial Section Header */}
        {/* Editorial Section Header */}
        <div className="mb-8">
          <h1 className="font-serif text-3xl font-bold text-[#1F2A44] tracking-tight mb-2">
            Your Documents
          </h1>
          <p className="text-sm text-[#57657E] max-w-3xl leading-relaxed">
            Upload and interrogate research papers, diagrams, audio recordings, and video presentations with citation-grounded multimodal AI.
          </p>
        </div>

        {/* Global Feedback Banners */}
        {uploadError && (
          <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded text-red-700 text-xs font-medium flex items-center justify-between shadow-xs">
            <div className="flex items-center space-x-2">
              <AlertCircle className="w-4 h-4 text-red-600 shrink-0" />
              <span>{uploadError}</span>
            </div>
            <button
              onClick={() => setUploadError(null)}
              className="text-red-500 hover:text-red-800 text-xs underline font-mono ml-4 cursor-pointer"
            >
              Dismiss
            </button>
          </div>
        )}

        {uploadSuccess && (
          <div className="mb-6 p-4 bg-[#E6F5F4] border border-[#A3FAEF] rounded text-[#0F766E] text-xs font-medium flex items-center justify-between shadow-xs animate-in fade-in duration-200">
            <div className="flex items-center space-x-2">
              <CheckCircle2 className="w-4 h-4 text-[#0F766E] shrink-0" />
              <span>{uploadSuccess}</span>
            </div>
            <span className="text-[11px] font-mono text-[#0F766E]/80 font-semibold">Active Ingestion</span>
          </div>
        )}

        {/* 3 Upload Modality Cards */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-5 mb-10">
          {/* 1. PDF Document Card */}
          <div
            onClick={() => !uploadingType && fileInputRefPdf.current?.click()}
            className="group relative bg-white border border-[#D9DEE7] hover:border-[#0F766E] rounded-md p-5 transition-all duration-200 cursor-pointer shadow-xs hover:shadow-md active:scale-[0.99] flex flex-col justify-between"
          >
            <div>
              <div className="flex items-center justify-between mb-3">
                <div className="w-10 h-10 rounded bg-[#0F766E]/10 group-hover:bg-[#0F766E] text-[#0F766E] group-hover:text-white flex items-center justify-center transition-all duration-200 shadow-xs">
                  {uploadingType === "pdf" ? (
                    <Loader2 className="w-5 h-5 animate-spin" />
                  ) : (
                    <FileText className="w-5 h-5" />
                  )}
                </div>
                <span className="text-[11px] font-mono text-[#57657E] group-hover:text-[#0F766E] font-semibold tracking-wide">
                  .PDF
                </span>
              </div>
              <h3 className="font-serif font-semibold text-lg text-[#1F2A44] mb-1 group-hover:text-[#0F766E] transition-colors">
                PDF Research Paper
              </h3>
              <p className="text-xs text-[#57657E] leading-relaxed mb-4">
                Full-text extraction, OCR text parsing, and Gemini Vision figure and diagram summaries.
              </p>
            </div>

            <div className="pt-3 border-t border-[#F1F4F8] flex items-center justify-between text-xs font-medium text-[#0F766E]">
              <span className="inline-flex items-center font-medium">
                <Upload className="w-3.5 h-3.5 mr-1" />
                {uploadingType === "pdf" ? "Uploading..." : "Upload Paper (.pdf)"}
              </span>
              <span className="font-mono text-[11px] text-[#57657E] group-hover:text-[#0F766E]">
                Max 50MB
              </span>
            </div>
          </div>

          {/* 2. Audio Stream Card */}
          <div
            onClick={() => !uploadingType && fileInputRefAudio.current?.click()}
            className="group relative bg-white border border-[#D9DEE7] hover:border-purple-600 rounded-md p-5 transition-all duration-200 cursor-pointer shadow-xs hover:shadow-md active:scale-[0.99] flex flex-col justify-between"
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
                <span className="text-[11px] font-mono text-[#57657E] group-hover:text-purple-700 font-semibold tracking-wide">
                  .MP3 / .WAV
                </span>
              </div>
              <h3 className="font-serif font-semibold text-lg text-[#1F2A44] mb-1 group-hover:text-purple-700 transition-colors">
                Audio Recording
              </h3>
              <p className="text-xs text-[#57657E] leading-relaxed mb-4">
                Whisper speech-to-text transcription with timestamped citations and vector indexing.
              </p>
            </div>

            <div className="pt-3 border-t border-[#F1F4F8] flex items-center justify-between text-xs font-medium text-purple-700">
              <span className="inline-flex items-center font-medium">
                <Upload className="w-3.5 h-3.5 mr-1" />
                {uploadingType === "audio" ? "Uploading..." : "Upload Audio"}
              </span>
              <span className="font-mono text-[11px] text-[#57657E] group-hover:text-purple-700">
                Max 100MB
              </span>
            </div>
          </div>

          {/* 3. Video Session Card */}
          <div
            onClick={() => !uploadingType && fileInputRefVideo.current?.click()}
            className="group relative bg-white border border-[#D9DEE7] hover:border-amber-600 rounded-md p-5 transition-all duration-200 cursor-pointer shadow-xs hover:shadow-md active:scale-[0.99] flex flex-col justify-between"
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
                <span className="text-[11px] font-mono text-[#57657E] group-hover:text-amber-700 font-semibold tracking-wide">
                  .MP4
                </span>
              </div>
              <h3 className="font-serif font-semibold text-lg text-[#1F2A44] mb-1 group-hover:text-amber-700 transition-colors">
                Video Presentation
              </h3>
              <p className="text-xs text-[#57657E] leading-relaxed mb-4">
                Keyframe visual extraction aligned with audio transcription for multimodal video Q&A.
              </p>
            </div>

            <div className="pt-3 border-t border-[#F1F4F8] flex items-center justify-between text-xs font-medium text-amber-700">
              <span className="inline-flex items-center font-medium">
                <Upload className="w-3.5 h-3.5 mr-1" />
                {uploadingType === "video" ? "Uploading..." : "Upload Video (.mp4)"}
              </span>
              <span className="font-mono text-[11px] text-[#57657E] group-hover:text-amber-700">
                Max 200MB
              </span>
            </div>
          </div>
        </div>

        {/* Document Library Section */}
        <div className="bg-white border border-[#D9DEE7] rounded-md overflow-hidden shadow-xs">
          <div className="px-6 py-4 border-b border-[#D9DEE7] flex items-center justify-between bg-[#FAFBFD]">
            <div className="flex items-center space-x-2">
              <FolderOpen className="w-4 h-4 text-[#0F766E]" />
              <h2 className="font-serif font-semibold text-base text-[#1F2A44]">
                Document Library
              </h2>
              <span className="text-xs font-mono font-medium text-[#57657E] ml-2">
                ({documents.length} {documents.length === 1 ? "document" : "documents"})
              </span>
            </div>

            <button
              onClick={fetchDocuments}
              title="Refresh Catalog"
              className="inline-flex items-center text-xs font-mono text-[#57657E] hover:text-[#0F766E] px-2.5 py-1 rounded border border-[#D9DEE7] hover:border-[#0F766E] bg-white transition-all active:scale-95 cursor-pointer shadow-2xs"
            >
              <RefreshCw className={`w-3 h-3 mr-1.5 ${loadingDocs ? "animate-spin text-[#0F766E]" : ""}`} />
              Refresh
            </button>
          </div>


          {/* Table / Empty State Content */}
          {loadingDocs && documents.length === 0 ? (
            <div className="py-16 text-center text-xs font-mono text-[#57657E]">
              <Loader2 className="w-6 h-6 animate-spin mx-auto mb-2 text-[#0F766E]" />
              Loading research repository...
            </div>
          ) : documents.length === 0 ? (
            /* Empty State matching screen c964424b2cde4b319b474135c5496c2f */
            <div className="py-16 px-6 text-center max-w-md mx-auto">
              <div className="w-14 h-14 rounded-full bg-[#FAF4EB] text-[#B8862E] flex items-center justify-center mx-auto mb-4 border border-[#B8862E]/20">
                <Sparkles className="w-6 h-6" />
              </div>
              <h3 className="font-serif font-semibold text-xl text-[#1F2A44] mb-2">
                No Ingested Documents Yet
              </h3>
              <p className="text-xs text-[#57657E] leading-relaxed mb-6">
                Your archival repository is currently empty. Upload your first PDF research paper, audio recording, or video lecture above to initiate multimodal vector retrieval.
              </p>
              <button
                onClick={() => fileInputRefPdf.current?.click()}
                className="inline-flex items-center px-4 py-2 bg-[#0F766E] hover:bg-[#09534E] text-white text-xs font-medium rounded transition-colors shadow-xs cursor-pointer"
              >
                <Upload className="w-3.5 h-3.5 mr-1.5" />
                Upload "Attention Is All You Need"
              </button>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-[#D9DEE7] bg-[#F5F6F8]/60 text-[11px] font-mono uppercase tracking-wider text-[#57657E]">
                    <th className="py-3 px-6 font-semibold">Document Title</th>
                    <th className="py-3 px-4 font-semibold">Modality</th>
                    <th className="py-3 px-4 font-semibold">Status</th>
                    <th className="py-3 px-4 font-semibold hidden md:table-cell">Ingestion Date</th>
                    <th className="py-3 px-6 text-right font-semibold">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#D9DEE7] text-sm">
                  {documents.map((doc) => (
                    <tr
                      key={doc.id}
                      className="hover:bg-[#FAFBFD] transition-colors group"
                    >
                      <td className="py-4 px-6">
                        <div className="font-medium text-[#1F2A44] flex items-center space-x-2">
                          <span className="truncate max-w-[180px] sm:max-w-sm md:max-w-md font-sans">
                            {doc.filename}
                          </span>
                        </div>
                        <div className="text-[11px] font-mono text-[#8E9BAE] mt-0.5 hidden sm:block">
                          ID: {doc.id}
                        </div>
                      </td>

                      <td className="py-4 px-4 whitespace-nowrap">
                        {getModalityBadge(doc.filename)}
                      </td>

                      <td className="py-4 px-4 whitespace-nowrap">
                        {getStatusBadge(doc.status)}
                      </td>

                      <td className="py-4 px-4 whitespace-nowrap font-mono text-xs text-[#57657E] hidden md:table-cell">
                        <span className="inline-flex items-center">
                          <Clock className="w-3 h-3 mr-1 text-[#8E9BAE]" />
                          {formatDate(doc.created_at)}
                        </span>
                      </td>


                      <td className="py-4 px-6 text-right whitespace-nowrap">
                        <div className="flex items-center justify-end space-x-2">
                          {doc.status === "ready" && (
                            <button
                              onClick={() => router.push(`/chat/${doc.id}`)}
                              className="inline-flex items-center px-3 py-1.5 bg-[#0F766E] hover:bg-[#09534E] text-white text-xs font-medium rounded transition-colors shadow-xs cursor-pointer"
                            >
                              <MessageSquare className="w-3.5 h-3.5 mr-1.5" />
                              Chat
                            </button>
                          )}
                          {doc.status === "failed" && (
                            <div className="flex items-center space-x-1.5 mr-1">
                              <button
                                onClick={() => handleRetryDocument(doc.id)}
                                disabled={retryingDocId === doc.id}
                                title="Retry processing for failed document"
                                className="inline-flex items-center px-2.5 py-1 bg-amber-50 hover:bg-amber-100 text-amber-800 border border-amber-300 rounded text-xs font-mono transition-colors cursor-pointer disabled:opacity-50"
                              >
                                <RotateCw className={`w-3 h-3 mr-1 ${retryingDocId === doc.id ? "animate-spin" : ""}`} />
                                Retry
                              </button>
                            </div>
                          )}

                          {doc.status !== "ready" && doc.status !== "failed" && (
                            <span className="inline-flex items-center text-xs font-mono text-[#0F766E] font-medium mr-1">
                              <Loader2 className="w-3 h-3 mr-1 animate-spin" />
                              Ingesting...
                            </span>
                          )}
                          <button
                            onClick={() => setDocToDelete(doc)}
                            title="Delete document and remove all vectors"
                            className="p-1.5 text-[#8E9BAE] hover:text-red-600 hover:bg-red-50 rounded border border-transparent hover:border-red-200 transition-colors cursor-pointer"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </main>

      {/* Delete Confirmation Modal */}
      {docToDelete && (
        <div className="fixed inset-0 bg-black/40 backdrop-blur-xs flex items-center justify-center p-4 z-50 animate-in fade-in duration-150">
          <div className="bg-white border border-[#D9DEE7] rounded-md max-w-md w-full p-6 shadow-xl flex flex-col">
            <div className="flex items-start justify-between mb-4">
              <div className="flex items-center space-x-2 text-red-600">
                <AlertCircle className="w-5 h-5" />
                <h3 className="font-serif font-semibold text-lg text-[#1F2A44]">
                  Confirm Document Deletion
                </h3>
              </div>
              <button
                onClick={() => !isDeleting && setDocToDelete(null)}
                disabled={isDeleting}
                className="text-[#8E9BAE] hover:text-[#1F2A44] transition-colors p-1"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <p className="text-xs text-[#57657E] leading-relaxed mb-4">
              Are you sure you want to permanently delete{" "}
              <strong className="text-[#1F2A44] font-medium">&ldquo;{docToDelete.filename}&rdquo;</strong>?
            </p>

            <div className="bg-[#FAF4EB] border border-[#B8862E]/30 rounded p-3 mb-6 text-[11px] font-mono text-[#875B15] leading-normal">
              This action will permanently wipe the raw file, its Qdrant vector index chunks, docstore figures, L1/L2 caches, and all associated chat logs.
            </div>

            <div className="flex items-center justify-end space-x-3">
              <button
                type="button"
                onClick={() => setDocToDelete(null)}
                disabled={isDeleting}
                className="px-3.5 py-1.5 rounded border border-[#D9DEE7] text-xs font-medium text-[#57657E] hover:bg-[#F5F6F8] transition-colors cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleDeleteConfirmed}
                disabled={isDeleting}
                className="inline-flex items-center px-4 py-1.5 bg-red-600 hover:bg-red-700 disabled:bg-red-300 text-white text-xs font-medium rounded transition-colors shadow-xs cursor-pointer"
              >
                {isDeleting ? (
                  <>
                    <Loader2 className="w-3.5 h-3.5 mr-1.5 animate-spin" />
                    Deleting...
                  </>
                ) : (
                  <>
                    <Trash2 className="w-3.5 h-3.5 mr-1.5" />
                    Delete Document
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Archival Footer */}
      <footer className="border-t border-[#D9DEE7] bg-white py-4 px-6 mt-auto text-center text-xs font-mono text-[#57657E]">
        VisiDoc • Powered by Google Gemini & Multi-Vector Multimodal RAG Pipeline
      </footer>
    </div>
  );
}

