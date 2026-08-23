"use client";

import React, { useState, useEffect, useCallback } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { api, DocumentItem } from "@/lib/api";
import { Loader2 } from "lucide-react";
import { AppHeader } from "@/components/shell/AppHeader";
import { DocumentSidebar } from "@/components/shell/DocumentSidebar";
import { DeleteConfirmModal } from "@/components/shell/DeleteConfirmModal";
import { SourceViewerPanel, ActiveCitation } from "@/components/shell/SourceViewerPanel";
import { StudioEmptyState } from "@/components/workspace/StudioEmptyState";
import { ChatWorkspace } from "@/components/workspace/ChatWorkspace";

export default function UnifiedShellPage() {
  const router = useRouter();
  const { user, logout, loading: authLoading } = useAuth();

  // Shell & Document Library State
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [loadingDocs, setLoadingDocs] = useState(true);
  const [activeDoc, setActiveDoc] = useState<DocumentItem | null>(null);
  const [activeCitation, setActiveCitation] = useState<ActiveCitation | null>(null);
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);
  const [isSourceViewerOpen, setIsSourceViewerOpen] = useState(false);

  // Ingestion & Action State
  const [uploadingType, setUploadingType] = useState<string | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadSuccess, setUploadSuccess] = useState<string | null>(null);
  const [docToDelete, setDocToDelete] = useState<DocumentItem | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const [retryingDocId, setRetryingDocId] = useState<string | null>(null);

  // Auto-collapse sidebar and source viewer on mobile/tablet viewports
  useEffect(() => {
    if (typeof window !== "undefined") {
      const handleResize = () => {
        if (window.innerWidth < 1024) {
          setIsSidebarOpen(false);
          setIsSourceViewerOpen(false);
        } else {
          setIsSidebarOpen(true);
        }
      };
      handleResize();
      window.addEventListener("resize", handleResize);
      return () => window.removeEventListener("resize", handleResize);
    }
  }, []);

  const handleCloseMobile = useCallback(() => {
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

      // Deep linking via URL query param `?doc=<id>`
      if (typeof window !== "undefined") {
        const urlParams = new URLSearchParams(window.location.search);
        const docParam = urlParams.get("doc");
        if (docParam && !activeDoc) {
          const match = list.find((d) => d.id === docParam);
          if (match) {
            setActiveDoc(match);
            if (window.innerWidth >= 1280) {
              setIsSourceViewerOpen(true);
            }
          }
        }
      }
    } catch (err: unknown) {
      console.error("Failed to fetch documents:", err);
    } finally {
      setLoadingDocs(false);
    }
  }, [activeDoc]);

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

  // Document selection handler (client-side state with shallow URL sync)
  const handleSelectDocument = (doc: DocumentItem) => {
    setActiveDoc(doc);
    setActiveCitation(null);
    if (typeof window !== "undefined") {
      window.history.pushState(null, "", `?doc=${doc.id}`);
    }
  };

  // Reset to Studio Empty State
  const handleResetActiveDoc = () => {
    setActiveDoc(null);
    setActiveCitation(null);
    setIsSourceViewerOpen(false);
    if (typeof window !== "undefined") {
      window.history.pushState(null, "", "/");
    }
  };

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
    const deletedId = docToDelete.id;
    const deletedFilename = docToDelete.filename;
    setIsDeleting(true);
    try {
      // Optimistically remove from state so both sidebar and recent cards update instantly
      setDocuments((prev) => prev.filter((d) => d.id !== deletedId));
      if (activeDoc?.id === deletedId) {
        handleResetActiveDoc();
      }
      setDocToDelete(null);

      await api.deleteDocument(deletedId);
      setUploadSuccess(`"${deletedFilename}" and all associated vectors were successfully deleted.`);
      await fetchDocuments();
      setTimeout(() => setUploadSuccess(null), 5000);
    } catch (err: unknown) {
      if (err instanceof Error) {
        setUploadError(err.message);
      } else {
        setUploadError("Failed to delete document.");
      }
      await fetchDocuments();
    } finally {
      setIsDeleting(false);
    }
  };

  const handleRenameDocument = async (docId: string, newFilename: string) => {
    try {
      const res = await api.renameDocument(docId, newFilename);
      // Optimistically update documents state array
      setDocuments((prev) =>
        prev.map((d) => (d.id === docId ? { ...d, filename: res.filename } : d))
      );
      // If the renamed document is active, update activeDoc too so header and breadcrumbs reflect the new name immediately
      if (activeDoc?.id === docId) {
        setActiveDoc((prev) => (prev ? { ...prev, filename: res.filename } : null));
      }
    } catch (err: unknown) {
      if (err instanceof Error) {
        setUploadError(err.message);
      } else {
        setUploadError("Failed to rename document.");
      }
      throw err;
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
        onResetActiveDoc={handleResetActiveDoc}
      />

      {/* 2. Main 3-Panel Workspace Shell */}
      <div className="flex-1 flex overflow-hidden relative">
        {/* Left Panel: Persistent Collapsible Document Library */}
        <DocumentSidebar
          documents={documents}
          activeDocId={activeDoc?.id || null}
          onSelectDoc={handleSelectDocument}
          onNewDocClick={handleResetActiveDoc}
          onDeleteDoc={(doc) => setDocToDelete(doc)}
          onRenameDoc={handleRenameDocument}
          onRetryDoc={handleRetryDocument}
          retryingDocId={retryingDocId}
          loadingDocs={loadingDocs}
          onRefreshDocs={fetchDocuments}
          isOpen={isSidebarOpen}
          onCloseMobile={handleCloseMobile}
          onUploadFile={handleFileUpload}
          isUploading={!!uploadingType}
        />

        {/* Center Panel: Studio Empty State (no active doc) OR Chat Workspace (active doc) */}
        <main className="flex-1 flex flex-col h-full bg-cotton overflow-hidden relative">
          {activeDoc ? (
            <ChatWorkspace
              key={activeDoc.id}
              document={activeDoc}
              onSelectCitation={(cit) => {
                if (!cit || !cit.contextText || cit.contextText.trim() === "" || !cit.label) {
                  setActiveCitation(null);
                  return;
                }
                setActiveCitation(cit);
                setIsSourceViewerOpen(true);
              }}
              activeCitation={activeCitation}
            />
          ) : (
            <StudioEmptyState
              onFileUpload={handleFileUpload}
              uploadingType={uploadingType}
              uploadError={uploadError}
              uploadSuccess={uploadSuccess}
              onDismissError={() => setUploadError(null)}
              recentDocuments={documents}
              onSelectDocument={handleSelectDocument}
            />
          )}
        </main>

        {/* Right Panel: Collapsible Source Viewer (only available when document is active) */}
        {activeDoc && (
          <SourceViewerPanel
            activeCitation={activeCitation}
            isOpen={isSourceViewerOpen}
            onClose={() => setIsSourceViewerOpen(false)}
            documentFilename={activeDoc.filename}
            documentId={activeDoc.id}
            docModality={activeDoc.modality}
          />
        )}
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
