"use client";

import React, { useState } from "react";

import Link from "next/link";
import { User, LogOut, PanelLeftClose, PanelLeft, BookOpen, Layers, Sparkles, X, FileText, Volume2, Video, Info } from "lucide-react";
import { DocumentItem, DocumentStatusResponse } from "@/lib/api";
import { DocumentDetailsModal } from "./DocumentDetailsModal";

interface AppHeaderProps {
  userEmail?: string;
  onLogout: () => void;
  activeDoc: DocumentItem | DocumentStatusResponse | null;
  comparisonDocs?: DocumentItem[];
  onExitComparison?: () => void;
  isSidebarOpen: boolean;
  onToggleSidebar: () => void;
  isSourceViewerOpen: boolean;
  onToggleSourceViewer: () => void;
  onResetActiveDoc: () => void;
}

/** Concept 2: The Archival V Brand Logo Mark */
function ArchivalVLogo({ className = "w-7 h-7" }: { className?: string }) {
  return (
    <svg
      className={className}
      viewBox="0 0 32 32"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
    >
      <rect width="32" height="32" rx="7" fill="#0F766E" />
      <rect x="0.5" y="0.5" width="31" height="31" rx="6.5" stroke="#FAF4EB" strokeOpacity="0.2" strokeWidth="1" />
      <path d="M6.5 20.5L16 25.5L25.5 20.5" stroke="#FAF4EB" strokeOpacity="0.3" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M8 23.5L16 27.5L24 23.5" stroke="#B8862E" strokeOpacity="0.6" strokeWidth="1" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M8.5 7.5H13M10.75 7.5L15.8 22H17.2L11.75 7.5" fill="#FFFFFF" />
      <path d="M8.5 7.5H13" stroke="#FFFFFF" strokeWidth="1.2" strokeLinecap="round" />
      <path d="M15.8 22L22.5 7.5H25M21 7.5H25" stroke="#B8862E" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx="23.5" cy="7.5" r="1.5" fill="#FAF4EB" />
    </svg>
  );
}

function getModalityIcon(modality?: string) {
  if (modality === "audio") return <Volume2 className="w-3 h-3" />;
  if (modality === "video") return <Video className="w-3 h-3" />;
  return <FileText className="w-3 h-3" />;
}

export function AppHeader({
  userEmail,
  onLogout,
  activeDoc,
  comparisonDocs = [],
  onExitComparison,
  isSidebarOpen,
  onToggleSidebar,
  isSourceViewerOpen,
  onToggleSourceViewer,
  onResetActiveDoc,
}: AppHeaderProps) {
  const [showDetails, setShowDetails] = useState(false);
  const [selectedComparisonDoc, setSelectedComparisonDoc] = useState<DocumentItem | null>(null);
  const isComparison = comparisonDocs.length > 1;

  return (
    <header className="h-14 border-b border-fog bg-white flex items-center justify-between px-2.5 sm:px-4 md:px-5 shrink-0 z-50 shadow-xs">
      {/* Left Branding & Sidebar Toggle */}
      <div className="flex items-center gap-1.5 sm:gap-2.5 shrink-0">
        <button
          onClick={onToggleSidebar}
          title={isSidebarOpen ? "Collapse Document Library" : "Open Document Library"}
          className="p-1.5 text-ink-muted hover:text-lens-teal hover:bg-cotton-subtle rounded-sm transition-all cursor-pointer"
        >
          {isSidebarOpen ? (
            <PanelLeftClose className="w-4 h-4" />
          ) : (
            <PanelLeft className="w-4 h-4" />
          )}
        </button>

        <div
          onClick={onResetActiveDoc}
          className="flex items-center gap-1.5 cursor-pointer group shrink-0"
          title="Return to Studio Workspace"
        >
          <ArchivalVLogo className="w-6 h-6 sm:w-7 sm:h-7 shadow-xs group-hover:scale-105 transition-transform" />
          <div className="hidden sm:flex items-center gap-1">
            <span className="font-serif font-semibold text-sm sm:text-base text-ink tracking-tight group-hover:text-lens-teal transition-colors">
              VisiDoc
            </span>
          </div>
        </div>
      </div>

      {/* Center: Dual-State Archival Header Capsule */}
      {isComparison ? (
        /* Comparison Mode Capsule */
        <div className="flex items-center gap-1.5 sm:gap-2 min-w-0 mx-1 sm:mx-3">
          <div className="flex items-center gap-2 px-2.5 sm:px-3 py-1 bg-citation-gold-light border border-citation-gold/40 rounded-full shadow-2xs min-w-0">
            <div className="flex items-center justify-center w-4 h-4 rounded bg-citation-gold text-white shrink-0 shadow-2xs">
              <Sparkles className="w-2.5 h-2.5 text-white" />
            </div>
            <span className="font-mono text-xs font-semibold text-ink whitespace-nowrap">
              Comparing <span className="text-citation-gold font-bold">{comparisonDocs.length} Docs</span>
            </span>

            {/* Document title badges with max widths (hidden on smaller widths, visible on large screens) */}
            <div className="hidden lg:flex items-center gap-1.5 min-w-0 overflow-hidden pl-2 border-l border-citation-gold/30">
              {comparisonDocs.map((d, i) => (
                <React.Fragment key={d.id}>
                  {i > 0 && <span className="text-ink-faint font-mono text-[10px] select-none">vs</span>}
                  <span
                    className={`truncate max-w-[110px] xl:max-w-[150px] font-semibold px-1.5 py-0.5 rounded border text-[11px] ${
                      i === 0
                        ? "bg-lens-teal-light text-lens-teal border-lens-teal/30"
                        : i === 1
                        ? "bg-citation-gold-light text-citation-gold border-citation-gold/40"
                        : i === 2
                        ? "bg-purple-50 text-purple-700 border-purple-200"
                        : "bg-amber-50 text-amber-800 border-amber-200"
                    }`}
                    title={d.filename}
                  >
                    {d.filename}
                  </span>
                </React.Fragment>
              ))}
            </div>
          </div>

          {onExitComparison && (
            <button
              onClick={onExitComparison}
              className="flex items-center gap-1 px-1.5 sm:px-2 py-1 border border-red-200 hover:border-red-300 rounded bg-red-50/50 hover:bg-red-50 text-xs font-sans text-red-700 hover:text-red-800 transition-all cursor-pointer shrink-0 shadow-2xs active:scale-95"
              title="Exit Comparison Mode"
            >
              <X className="w-3.5 h-3.5 text-red-600 shrink-0" />
              <span className="text-[10px] sm:text-[11px] font-medium whitespace-nowrap">Exit</span>
            </button>
          )}
        </div>
      ) : activeDoc ? (
        /* Single-Document Mode Capsule - Expanded Space & Tap to View Full Details */
        <div
          onClick={() => setShowDetails(true)}
          title={`${activeDoc.filename} (Tap to view full name & details)`}
          className="flex items-center gap-2 px-2.5 sm:px-3 py-1 bg-cotton-subtle hover:bg-cotton border border-fog hover:border-fog-dark rounded-full shadow-2xs transition-all flex-1 min-w-0 max-w-[260px] sm:max-w-sm md:max-w-lg mx-1 sm:mx-3 cursor-pointer group active:scale-98"
        >
          <div className="flex items-center justify-center w-4 h-4 sm:w-5 sm:h-5 rounded bg-lens-teal text-white shrink-0 shadow-2xs group-hover:bg-lens-teal-dark transition-colors">
            {getModalityIcon(activeDoc.modality)}
          </div>
          <span className="font-mono text-xs font-semibold text-ink truncate leading-none flex-1 min-w-0 group-hover:text-lens-teal transition-colors">
            {activeDoc.filename}
          </span>
          <div className="flex items-center gap-1.5 pl-2 border-l border-fog shrink-0">
            <span
              className={`w-1.5 h-1.5 rounded-full ${
                activeDoc.status === "ready"
                  ? "bg-status-ready"
                  : activeDoc.status === "partial"
                  ? "bg-amber-500"
                  : activeDoc.status === "failed"
                  ? "bg-status-failed"
                  : "bg-lens-teal animate-pulse"
              }`}
            />
            <span
              className={`hidden sm:inline font-mono text-[9px] sm:text-[10px] uppercase tracking-wider font-bold ${
                activeDoc.status === "ready"
                  ? "text-status-ready"
                  : activeDoc.status === "partial"
                  ? "text-[#B45309]"
                  : activeDoc.status === "failed"
                  ? "text-status-failed"
                  : "text-lens-teal"
              }`}
            >
              {activeDoc.status}
            </span>
          </div>
        </div>
      ) : null}

      {/* Right Actions: Source Viewer Toggle & User Profile */}
      <div className="flex items-center gap-1.5 sm:gap-2 md:gap-3 shrink-0">
        {(activeDoc || isComparison) && (
          <button
            onClick={onToggleSourceViewer}
            className={`flex items-center gap-1 sm:gap-1.5 px-2 sm:px-2.5 py-1 rounded-sm border text-xs font-mono transition-all active:scale-95 cursor-pointer ${
              isSourceViewerOpen
                ? "border-lens-teal bg-lens-teal-light text-lens-teal font-medium"
                : "border-fog bg-white text-ink-muted hover:text-ink hover:border-fog-dark"
            }`}
            title="Toggle Source Viewer Panel"
          >
            <BookOpen className="w-3.5 h-3.5 shrink-0" />
            <span className="hidden md:inline">
              {isSourceViewerOpen ? "Hide Sources" : "Sources"}
            </span>
          </button>
        )}

        {userEmail && (
          <div className="hidden xl:flex items-center gap-1.5 text-xs font-mono text-ink bg-cotton px-2.5 py-1 rounded border border-fog">
            <div className="w-1.5 h-1.5 rounded-full bg-status-ready" />
            <span className="truncate max-w-[160px]">{userEmail}</span>
          </div>
        )}

        <button
          onClick={onLogout}
          title="Sign Out"
          className="inline-flex items-center text-xs font-medium text-ink-muted hover:text-status-failed px-1.5 sm:px-2 py-1 rounded border border-fog hover:border-status-failed/30 bg-white transition-colors cursor-pointer active:scale-95 shrink-0"
        >
          <LogOut className="w-3.5 h-3.5 sm:mr-1 shrink-0" />
          <span className="hidden sm:inline">Logout</span>
        </button>
      </div>

      {/* Full Document Overview Modal on Tap */}
      <DocumentDetailsModal
        doc={showDetails ? activeDoc : selectedComparisonDoc}
        onClose={() => {
          setShowDetails(false);
          setSelectedComparisonDoc(null);
        }}
      />
    </header>
  );
}
