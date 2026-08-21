"use client";

import React, { useState, useEffect, useCallback } from "react";

import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { api, DocumentItem } from "@/lib/api";
import { Loader2 } from "lucide-react";
import { AppHeader } from "@/components/shell/AppHeader";
import { DocumentSidebar } from "@/components/shell/DocumentSidebar";
import { DeleteConfirmModal } from "@/components/shell/DeleteConfirmModal";
import { StudioEmptyState } from "@/components/workspace/StudioEmptyState";

export default function UnifiedShellPage() {
  const router = useRouter();
  const { user, logout, loading: authLoading } = useAuth();

  // Shell & Document Library State
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [loadingDocs, setLoadingDocs] = useState(true);
  const [activeDoc, setActiveDoc] = useState<DocumentItem | null>(null);
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);
  const [isSourceViewerOpen, setIsSourceViewerOpen] = useState(false);

  // Ingestion & Action State
  const [uploadingType, setUploadingType] = useState<string | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadSuccess, setUploadSuccess] = useState<string | null>(null);
  const [docToDelete, setDocToDelete] = useState<DocumentItem | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const [retryingDocId, setRetryingDocId] = useState<string | null>(null);


  // Auto-collapse sidebar on small screens (<1024px)
  useEffect(() => {
    if (typeof window !== "undefined" && window.innerWidth < 1024) {
      setIsSidebarOpen(false);
    }
  }, []);

  // Auth Protection
  useEffect(() => {
    if (!authLoading && !user) {
      router.replace("/login");
    }
  }, [authLoading, user, router]);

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

  // Live Ingestion Polling: Poll every 2.5s if any document is processing or uploaded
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

  // Handle Retry Ingestion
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

  // Handle File Upload
  const handleFileUpload = async (file: File, modalityType: string) => {
    setUploadingType(modalityType);
    setUploadError(null);
    setUploadSuccess(null);

    try {
      await api.uploadFile(file);
      setUploadSuccess(`"${file.name}" uploaded successfully. Ingestion in progress...`);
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

  // Handle Idempotent Deletion
  const handleDeleteConfirmed = async () => {
    if (!docToDelete) return;
    setIsDeleting(true);
    try {
      await api.deleteDocument(docToDelete.id);
      setUploadSuccess(`"${docToDelete.filename}" and all associated vectors were successfully deleted.`);
      if (activeDoc?.id === docToDelete.id) {
        setActiveDoc(null);
      }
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

  if (authLoading) {
    return (
      <div className="min-h-screen bg-cotton flex items-center justify-center">
        <div className="flex items-center space-x-2 text-lens-teal font-mono text-sm">
          <Loader2 className="w-5 h-5 animate-spin" />
          <span>Validating Scholar Session...</span>
        </div>
      </div>
    );
  }

  return (
    <div className="h-screen flex flex-col font-sans bg-cotton text-ink overflow-hidden selection:bg-lens-teal selection:text-white">
      {/* 1. Persistent Top Header */}
      <AppHeader
        userEmail={user?.email}
        onLogout={logout}
        activeDoc={activeDoc}
        isSidebarOpen={isSidebarOpen}
        onToggleSidebar={() => setIsSidebarOpen((prev) => !prev)}
        isSourceViewerOpen={isSourceViewerOpen}
        onToggleSourceViewer={() => setIsSourceViewerOpen((prev) => !prev)}
        onResetActiveDoc={() => setActiveDoc(null)}
      />

      {/* 2. Main 3-Panel Workspace Shell */}
      <div className="flex-1 flex overflow-hidden relative">
        {/* Left Panel: Persistent Collapsible Document Library */}
        <DocumentSidebar
          documents={documents}
          activeDocId={activeDoc?.id || null}
          onSelectDoc={(doc) => setActiveDoc(doc)}
          onNewDocClick={() => setActiveDoc(null)}
          onDeleteDoc={(doc) => setDocToDelete(doc)}
          onRetryDoc={handleRetryDocument}
          retryingDocId={retryingDocId}
          loadingDocs={loadingDocs}
          onRefreshDocs={fetchDocuments}
          isOpen={isSidebarOpen}
          onCloseMobile={() => setIsSidebarOpen(false)}
        />

        {/* Center Panel: Studio Empty State (Step 1) / Chat Workspace (Step 2) */}
        <main className="flex-1 flex flex-col h-full bg-cotton overflow-hidden relative">
          <StudioEmptyState
            onFileUpload={handleFileUpload}
            uploadingType={uploadingType}
            uploadError={uploadError}
            uploadSuccess={uploadSuccess}
            onDismissError={() => setUploadError(null)}
            recentDocuments={documents}
            onSelectDocument={(doc) => setActiveDoc(doc)}
          />
        </main>
      </div>

      {/* 3. Global Deletion Confirmation Modal */}
      <DeleteConfirmModal
        doc={docToDelete}
        isDeleting={isDeleting}
        onConfirm={handleDeleteConfirmed}
        onCancel={() => setDocToDelete(null)}
      />
    </div>
  );
}
