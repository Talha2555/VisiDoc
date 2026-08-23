"use client";

import React from "react";

import Link from "next/link";
import { User, LogOut, PanelLeftClose, PanelLeft, BookOpen, Layers, Sparkles, X } from "lucide-react";
import { DocumentItem, DocumentStatusResponse } from "@/lib/api";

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
  const isComparison = comparisonDocs.length > 1;
  return (
    <header className="h-14 border-b border-fog bg-white flex items-center justify-between px-3 md:px-5 shrink-0 z-30 shadow-xs">
      {/* Left Branding & Sidebar Toggle */}
      <div className="flex items-center gap-2.5 md:gap-3 overflow-hidden">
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
          className="flex items-center gap-2 cursor-pointer group shrink-0"
          title="Return to Studio Workspace"
        >
          <div className="w-7 h-7 rounded bg-lens-teal text-white flex items-center justify-center font-serif font-bold text-sm shadow-xs group-hover:bg-lens-teal-dark transition-colors">
            V
          </div>
          <div className="hidden sm:flex items-center gap-1.5">
            <span className="font-serif font-semibold text-base text-ink tracking-tight group-hover:text-lens-teal transition-colors">
              VisiDoc
            </span>
            <span className="text-[10px] font-mono uppercase px-1 py-0.2 rounded bg-citation-gold-light text-citation-gold border border-citation-gold/30 font-medium">
              Scholar
            </span>
          </div>
        </div>

        {/* Center: Comparison Mode Banner OR Active Document Title */}
        {isComparison ? (
          <>
            <div className="h-4 w-px bg-fog mx-1 shrink-0" />
            
            {/* Mobile View (< md): Compact, non-overflowing badge + explicit Exit button */}
            <div className="flex md:hidden items-center gap-2 min-w-0">
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-citation-gold-light border border-citation-gold/40 text-citation-gold font-mono text-[11px] font-semibold shrink-0">
                <Sparkles className="w-3 h-3 shrink-0" />
                <span>{comparisonDocs.length} Docs Comparing</span>
              </span>

              {onExitComparison && (
                <button
                  onClick={onExitComparison}
                  className="inline-flex items-center gap-1 px-2 py-1 border border-red-200 hover:border-red-300 rounded bg-red-50/50 hover:bg-red-50 text-red-700 text-xs font-sans font-medium transition-all cursor-pointer shrink-0 shadow-2xs active:scale-95"
                  title="Exit Comparison Mode"
                >
                  <X className="w-3.5 h-3.5 text-red-600 shrink-0" />
                  <span>Exit</span>
                </button>
              )}
            </div>

            {/* Desktop View (>= md): Full comparison titles and colored document pills */}
            <div className="hidden md:flex items-center gap-3 min-w-0">
              <div className="flex flex-col min-w-0">
                <span className="font-mono text-[9px] uppercase tracking-widest text-ink-faint font-semibold">
                  Comparison View ({comparisonDocs.length} Documents)
                </span>
                <div className="flex items-center gap-1.5 min-w-0 overflow-hidden text-xs font-sans text-ink">
                  <span className="text-ink-muted font-medium">Comparing:</span>
                  {comparisonDocs.map((d, i) => (
                    <React.Fragment key={d.id}>
                      {i > 0 && <span className="text-ink-faint font-mono text-[10px]">vs</span>}
                      <span
                        className={`truncate max-w-[130px] lg:max-w-[180px] font-semibold px-1.5 py-0.5 rounded border text-xs ${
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
                  className="flex items-center gap-1 px-2.5 py-1 border border-fog hover:border-ink-muted/50 rounded bg-white hover:bg-cotton text-xs font-sans text-ink transition-all cursor-pointer shrink-0 ml-1 shadow-2xs active:scale-95"
                  title="Exit Comparison Mode"
                >
                  <span className="text-[11px] font-medium">Exit Comparison</span>
                  <X className="w-3.5 h-3.5 text-ink-muted" />
                </button>
              )}
            </div>
          </>
        ) : activeDoc ? (
          <>
            <div className="h-4 w-px bg-fog mx-1 shrink-0" />
            <div className="flex items-center gap-2 min-w-0">
              <span className="font-serif text-sm font-semibold text-ink truncate max-w-[160px] sm:max-w-xs md:max-w-md">
                {activeDoc.filename}
              </span>
              <span
                className={`hidden md:inline-flex archival-pill text-[10px] uppercase tracking-wider ${
                  activeDoc.status === "ready"
                    ? "bg-status-ready-bg text-status-ready"
                    : activeDoc.status === "failed"
                    ? "bg-status-failed-bg text-status-failed"
                    : "bg-status-analyzing-bg text-status-analyzing"
                }`}
              >
                {activeDoc.status}
              </span>
            </div>
          </>
        ) : null}
      </div>

      {/* Right Actions: Source Viewer Toggle & User Profile */}
      <div className="flex items-center gap-2 md:gap-3">
        {(activeDoc || isComparison) && (
          <button
            onClick={onToggleSourceViewer}
            className={`flex items-center gap-1.5 px-2.5 py-1 rounded-sm border text-xs font-mono transition-all active:scale-95 cursor-pointer ${
              isSourceViewerOpen
                ? "border-lens-teal bg-lens-teal-light text-lens-teal font-medium"
                : "border-fog bg-white text-ink-muted hover:text-ink hover:border-fog-dark"
            }`}
            title="Toggle Source Viewer Panel"
          >
            <BookOpen className="w-3.5 h-3.5" />
            <span className="hidden md:inline">
              {isSourceViewerOpen ? "Hide Sources" : "Sources"}
            </span>
          </button>
        )}

        {userEmail && (
          <div className="hidden lg:flex items-center gap-1.5 text-xs font-mono text-ink bg-cotton px-2.5 py-1 rounded border border-fog">
            <div className="w-1.5 h-1.5 rounded-full bg-status-ready" />
            <span className="truncate max-w-[180px]">{userEmail}</span>
          </div>
        )}

        <button
          onClick={onLogout}
          title="Sign Out"
          className="inline-flex items-center text-xs font-medium text-ink-muted hover:text-status-failed px-2 py-1 rounded border border-fog hover:border-status-failed/30 bg-white transition-colors cursor-pointer active:scale-95"
        >
          <LogOut className="w-3.5 h-3.5 mr-1" />
          <span className="hidden sm:inline">Logout</span>
        </button>
      </div>
    </header>
  );
}
