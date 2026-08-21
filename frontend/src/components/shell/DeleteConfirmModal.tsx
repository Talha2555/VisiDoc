"use client";

import React from "react";

import { AlertTriangle, Loader2 } from "lucide-react";
import { DocumentItem } from "@/lib/api";

interface DeleteConfirmModalProps {
  doc: DocumentItem | null;
  isDeleting: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}


export function DeleteConfirmModal({
  doc,
  isDeleting,
  onConfirm,
  onCancel,
}: DeleteConfirmModalProps) {
  if (!doc) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4 animate-in fade-in duration-150">
      <div className="bg-white border border-fog rounded-md max-w-md w-full p-6 shadow-xl animate-in zoom-in-95 duration-150">
        <div className="flex items-start gap-3.5 mb-4">
          <div className="w-10 h-10 rounded-full bg-red-50 border border-red-200 text-status-failed flex items-center justify-center shrink-0">
            <AlertTriangle className="w-5 h-5" />
          </div>
          <div>
            <h3 className="font-serif font-semibold text-lg text-ink">
              Delete Document & Vectors
            </h3>
            <p className="text-xs text-ink-muted mt-1 leading-relaxed">
              Are you sure you want to permanently delete{" "}
              <strong className="text-ink font-mono">{doc.filename}</strong>?
            </p>
          </div>
        </div>

        <div className="bg-cotton p-3 rounded border border-fog text-xs font-mono text-ink-muted mb-6 leading-relaxed">
          <p className="font-semibold text-ink mb-1">Idempotent Cleanup Targets:</p>
          <ul className="list-disc list-inside space-y-0.5 text-[11px]">
            <li>Raw uploaded files from storage</li>
            <li>PostgreSQL document & chat records</li>
            <li>Qdrant dense vector embeddings</li>
            <li>Redis L1 exact & L2 semantic cache entries</li>
          </ul>
        </div>

        <div className="flex items-center justify-end gap-3">
          <button
            onClick={onCancel}
            disabled={isDeleting}
            className="px-3.5 py-1.5 rounded border border-fog text-xs font-medium text-ink hover:bg-cotton transition-colors cursor-pointer disabled:opacity-50"
          >
            Cancel
          </button>
          <button
            onClick={onConfirm}
            disabled={isDeleting}
            className="px-4 py-1.5 rounded bg-status-failed hover:bg-red-700 text-white text-xs font-medium transition-all shadow-xs cursor-pointer inline-flex items-center disabled:opacity-50 active:scale-95"
          >
            {isDeleting ? (
              <>
                <Loader2 className="w-3.5 h-3.5 mr-1.5 animate-spin" />
                Deleting...
              </>
            ) : (
              "Delete Permanently"
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
