"use client";

import React, { useState } from "react";
import { Check, Copy } from "lucide-react";

interface MarkdownRendererProps {
  content: string;
  className?: string;
  onCitationClick?: (citation: string) => void;
}

/**
 * Render inline markdown styles: Bold, Italic, Inline Code, Links, and Citation Chips.
 */
function renderInlineMarkdown(
  text: string,
  onCitationClick?: (citation: string) => void
): React.ReactNode {
  const tokens = [];
  let remaining = text;
  let key = 0;

  while (remaining.length > 0) {
    // 1. Code inline: `code`
    const codeMatch = remaining.match(/^`([^`]+)`/);
    if (codeMatch) {
      tokens.push(
        <code
          key={`code-${key++}`}
          className="font-mono text-xs px-1.5 py-0.5 rounded bg-cotton-subtle border border-fog text-lens-teal font-medium"
        >
          {codeMatch[1]}
        </code>
      );
      remaining = remaining.slice(codeMatch[0].length);
      continue;
    }

    // 2. Bold + Italic: ***text*** or ___text___
    const boldItalicMatch = remaining.match(/^(\*\*\*|___)(.+?)\1/);
    if (boldItalicMatch) {
      tokens.push(
        <strong key={`bi-${key++}`} className="font-bold italic text-ink">
          {renderInlineMarkdown(boldItalicMatch[2], onCitationClick)}
        </strong>
      );
      remaining = remaining.slice(boldItalicMatch[0].length);
      continue;
    }

    // 3. Bold: **text** or __text__
    const boldMatch = remaining.match(/^(\*\*|__)(.+?)\1/);
    if (boldMatch) {
      tokens.push(
        <strong key={`b-${key++}`} className="font-semibold text-ink">
          {renderInlineMarkdown(boldMatch[2], onCitationClick)}
        </strong>
      );
      remaining = remaining.slice(boldMatch[0].length);
      continue;
    }

    // 4. Italic: *text* or _text_
    const italicMatch = remaining.match(/^(\*|_)(.+?)\1/);
    if (italicMatch && !remaining.startsWith("**") && !remaining.startsWith("__")) {
      tokens.push(
        <em key={`i-${key++}`} className="italic text-ink">
          {renderInlineMarkdown(italicMatch[2], onCitationClick)}
        </em>
      );
      remaining = remaining.slice(italicMatch[0].length);
      continue;
    }

    // 5. Link: [text](url)
    const linkMatch = remaining.match(/^\[([^\]]+)\]\(([^)]+)\)/);
    if (linkMatch) {
      tokens.push(
        <a
          key={`a-${key++}`}
          href={linkMatch[2]}
          target="_blank"
          rel="noopener noreferrer"
          className="text-lens-teal hover:underline font-medium"
        >
          {linkMatch[1]}
        </a>
      );
      remaining = remaining.slice(linkMatch[0].length);
      continue;
    }

    // 6. Inline Citation Tag: [Pg. X], [Page X], [Doc, Pg. X], [MM:SS], [Pg. 1, 10]
    const citationMatch = remaining.match(
      /^\[((?:[^\]]+?,\s*(?:pg\.?\s*|page\s*)?\d{1,3}(?:\s*,\s*(?:pg\.?|page)?\s*\d{1,3})*)|(?:[^\]]+?,\s*\d{1,2}:\d{2})|(?:pg\.?\s*|page\s*)?\d{1,3}(?:\s*,\s*(?:pg\.?|page)?\s*\d{1,3})*|\d{1,2}:\d{2}(?:\s*[-–]\s*\d{1,2}:\d{2})*)\](?!\()/i
    );
    if (citationMatch) {
      const citText = citationMatch[1].trim();

      // Check if this citation references multiple comma-separated pages (e.g. "Pg. 1, 10" or "Doc.pdf, Pg. 1, 10")
      let multiPage: { docPrefix: string; pages: string[] } | null = null;
      if (!/\d{1,2}:\d{2}/.test(citText) && citText.includes(",")) {
        const parts = citText.split(",");
        let docPrefix = "";
        let pageParts = parts;
        const firstPart = parts[0].trim();
        const lowerFirst = firstPart.toLowerCase();

        // If first part is a document name (has extension or no digits)
        if (/\.(pdf|mp4|mp3|png|jpg|jpeg|webp)$/i.test(lowerFirst) || !/\d/.test(firstPart)) {
          docPrefix = `${firstPart}, `;
          pageParts = parts.slice(1);
        }

        const pages: string[] = [];
        for (const p of pageParts) {
          const nums = p.match(/\b\d{1,3}\b/g);
          if (nums) {
            pages.push(...nums);
          }
        }

        if (pages.length > 1) {
          multiPage = { docPrefix, pages };
        }
      }

      if (multiPage) {
        tokens.push(
          <span
            key={`cit-${key++}`}
            className="inline-flex items-center gap-0.5 mx-0.5 px-1.5 py-0.2 rounded bg-lens-teal-light text-lens-teal font-mono text-[11px] font-semibold border border-lens-teal/40 align-baseline shadow-2xs select-none"
          >
            <span>[</span>
            {multiPage.docPrefix && <span>{multiPage.docPrefix}</span>}
            <span>Pg. </span>
            {multiPage.pages.map((pg, idx) => (
              <React.Fragment key={idx}>
                {idx > 0 && <span>, </span>}
                {onCitationClick ? (
                  <button
                    type="button"
                    onClick={() => onCitationClick(`${multiPage!.docPrefix}Pg. ${pg}`)}
                    className="hover:underline hover:text-lens-teal-dark hover:bg-lens-teal/20 rounded px-0.5 cursor-pointer active:scale-95 transition-colors font-bold"
                    title={`Inspect source for ${multiPage!.docPrefix}Pg. ${pg}`}
                  >
                    {pg}
                  </button>
                ) : (
                  <span>{pg}</span>
                )}
              </React.Fragment>
            ))}
            <span>]</span>
          </span>
        );
      } else if (onCitationClick) {
        tokens.push(
          <button
            key={`cit-${key++}`}
            type="button"
            onClick={() => onCitationClick(citText)}
            className="inline-flex items-center gap-1 mx-0.5 px-1.5 py-0.2 rounded bg-lens-teal-light hover:bg-lens-teal text-lens-teal hover:text-white font-mono text-[11px] font-semibold border border-lens-teal/40 transition-colors align-baseline shadow-2xs cursor-pointer active:scale-95"
            title={`Inspect source for ${citText}`}
          >
            [{citText}]
          </button>
        );
      } else {
        tokens.push(
          <span
            key={`cit-${key++}`}
            className="inline-flex items-center gap-1 mx-0.5 px-1.5 py-0.2 rounded bg-lens-teal-light/60 text-lens-teal font-mono text-[11px] font-semibold border border-lens-teal/30 align-baseline select-none"
          >
            [{citText}]
          </span>
        );
      }
      remaining = remaining.slice(citationMatch[0].length);
      continue;
    }

    // Plain text chunk up to next special character
    const nextSpecial = remaining.search(/[`*_\[]/);
    if (nextSpecial === -1) {
      tokens.push(remaining);
      break;
    } else if (nextSpecial === 0) {
      tokens.push(remaining[0]);
      remaining = remaining.slice(1);
    } else {
      tokens.push(remaining.slice(0, nextSpecial));
      remaining = remaining.slice(nextSpecial);
    }
  }

  return tokens;
}

/**
 * Code Block with syntax styling and copy button
 */
function CodeBlock({ code, language }: { code: string; language: string }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard.writeText(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="relative my-3 rounded-md bg-[#1E293B] text-[#F1F5F9] border border-fog-dark/40 overflow-hidden shadow-xs">
      <div className="flex items-center justify-between px-3.5 py-1.5 bg-[#0F172A] border-b border-[#334155] text-[11px] font-mono text-[#94A3B8]">
        <span className="uppercase">{language || "Code"}</span>
        <button
          onClick={handleCopy}
          className="flex items-center gap-1 text-[#94A3B8] hover:text-white transition-colors cursor-pointer py-0.5 px-1.5 rounded hover:bg-white/10"
          title="Copy code"
        >
          {copied ? (
            <>
              <Check className="w-3 h-3 text-emerald-400" />
              <span className="text-[10px] text-emerald-400">Copied</span>
            </>
          ) : (
            <>
              <Copy className="w-3 h-3" />
              <span className="text-[10px]">Copy</span>
            </>
          )}
        </button>
      </div>
      <pre className="p-3.5 overflow-x-auto text-xs font-mono leading-relaxed selection:bg-lens-teal selection:text-white">
        <code>{code}</code>
      </pre>
    </div>
  );
}

/**
 * Table parser and renderer
 */
function MarkdownTable({ lines, onCitationClick }: { lines: string[]; onCitationClick?: (citation: string) => void }) {
  if (lines.length < 2) return null;

  const parseRow = (line: string) =>
    line
      .split("|")
      .slice(1, -1)
      .map((cell) => cell.trim());

  const headers = parseRow(lines[0]);
  const dataRows = lines.slice(2).map(parseRow);

  return (
    <div className="my-3 overflow-x-auto rounded border border-fog shadow-2xs">
      <table className="w-full border-collapse text-xs font-sans">
        <thead>
          <tr className="bg-cotton-subtle border-b border-fog">
            {headers.map((h, idx) => (
              <th
                key={idx}
                className="px-3 py-2 text-left font-serif font-semibold text-ink border-r border-fog last:border-r-0"
              >
                {renderInlineMarkdown(h, onCitationClick)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {dataRows.map((row, rIdx) => (
            <tr
              key={rIdx}
              className="border-b border-fog last:border-b-0 hover:bg-cotton-subtle/60 transition-colors"
            >
              {row.map((cell, cIdx) => (
                <td
                  key={cIdx}
                  className="px-3 py-2 text-ink border-r border-fog last:border-r-0"
                >
                  {renderInlineMarkdown(cell, onCitationClick)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function MarkdownRenderer({ content, className = "", onCitationClick }: MarkdownRendererProps) {
  if (!content) return null;

  const rawLines = content.split("\n");
  const elements: React.ReactNode[] = [];
  let lineIdx = 0;
  let elemKey = 0;

  while (lineIdx < rawLines.length) {
    const line = rawLines[lineIdx];

    // 1. Code Block: ```lang
    if (line.trim().startsWith("```")) {
      const lang = line.trim().slice(3).trim();
      const codeLines: string[] = [];
      lineIdx++;
      while (lineIdx < rawLines.length && !rawLines[lineIdx].trim().startsWith("```")) {
        codeLines.push(rawLines[lineIdx]);
        lineIdx++;
      }
      lineIdx++; // skip closing ```
      elements.push(
        <CodeBlock
          key={`codeblock-${elemKey++}`}
          code={codeLines.join("\n")}
          language={lang}
        />
      );
      continue;
    }

    // 2. Table Block: starts with | and next line has |---|
    if (
      line.trim().startsWith("|") &&
      lineIdx + 1 < rawLines.length &&
      rawLines[lineIdx + 1].includes("|") &&
      rawLines[lineIdx + 1].includes("-")
    ) {
      const tableLines: string[] = [];
      while (lineIdx < rawLines.length && rawLines[lineIdx].trim().startsWith("|")) {
        tableLines.push(rawLines[lineIdx]);
        lineIdx++;
      }
      elements.push(<MarkdownTable key={`table-${elemKey++}`} lines={tableLines} onCitationClick={onCitationClick} />);
      continue;
    }

    // 3. Headings: #, ##, ###, ####
    const headingMatch = line.match(/^(#{1,4})\s+(.+)$/);
    if (headingMatch) {
      const level = headingMatch[1].length;
      const text = headingMatch[2];
      if (level === 1) {
        elements.push(
          <h1
            key={`h1-${elemKey++}`}
            className="font-serif text-lg md:text-xl font-bold text-ink mt-3 mb-1.5 pb-1 border-b border-fog"
          >
            {renderInlineMarkdown(text, onCitationClick)}
          </h1>
        );
      } else if (level === 2) {
        elements.push(
          <h2
            key={`h2-${elemKey++}`}
            className="font-serif text-base md:text-lg font-bold text-ink mt-2.5 mb-1"
          >
            {renderInlineMarkdown(text, onCitationClick)}
          </h2>
        );
      } else if (level === 3) {
        elements.push(
          <h3
            key={`h3-${elemKey++}`}
            className="font-serif text-sm md:text-base font-semibold text-ink mt-2 mb-1"
          >
            {renderInlineMarkdown(text, onCitationClick)}
          </h3>
        );
      } else {
        elements.push(
          <h4
            key={`h4-${elemKey++}`}
            className="font-serif text-xs md:text-sm font-semibold text-ink-muted uppercase tracking-wider mt-2 mb-1"
          >
            {renderInlineMarkdown(text, onCitationClick)}
          </h4>
        );
      }
      lineIdx++;
      continue;
    }

    // 4. Blockquote: > text
    if (line.trim().startsWith(">")) {
      const quoteLines: string[] = [];
      while (lineIdx < rawLines.length && rawLines[lineIdx].trim().startsWith(">")) {
        quoteLines.push(rawLines[lineIdx].replace(/^>\s?/, ""));
        lineIdx++;
      }
      elements.push(
        <blockquote
          key={`quote-${elemKey++}`}
          className="border-l-3 border-citation-gold pl-3 py-1 my-2 bg-citation-gold-light/40 rounded-r text-ink-muted italic text-xs md:text-sm leading-relaxed"
        >
          {quoteLines.map((ql, qIdx) => (
            <p key={qIdx} className={qIdx > 0 ? "mt-1" : ""}>
              {renderInlineMarkdown(ql, onCitationClick)}
            </p>
          ))}
        </blockquote>
      );
      continue;
    }

    // 5. Horizontal rule: --- or ***
    if (line.trim().match(/^(-{3,}|\*{3,}|_{3,})$/)) {
      elements.push(<hr key={`hr-${elemKey++}`} className="border-fog my-3" />);
      lineIdx++;
      continue;
    }

    // 6. Unordered List: - item or * item
    if (line.match(/^(\s*)([-*+])\s+(.+)$/)) {
      const listItems: { indent: number; text: string }[] = [];
      while (lineIdx < rawLines.length) {
        const itemMatch = rawLines[lineIdx].match(/^(\s*)([-*+])\s+(.+)$/);
        if (itemMatch) {
          listItems.push({
            indent: itemMatch[1].length,
            text: itemMatch[3],
          });
          lineIdx++;
        } else if (rawLines[lineIdx].trim() === "") {
          if (lineIdx + 1 < rawLines.length && rawLines[lineIdx + 1].match(/^(\s*)([-*+])\s+(.+)$/)) {
            lineIdx++;
          } else {
            break;
          }
        } else {
          break;
        }
      }

      elements.push(
        <ul key={`ul-${elemKey++}`} className="my-2 space-y-1.5 pl-1">
          {listItems.map((item, idx) => (
            <li
              key={idx}
              style={{ marginLeft: `${Math.min(item.indent * 0.75, 2)}rem` }}
              className="flex items-start gap-2 text-xs md:text-sm text-ink leading-relaxed"
            >
              <span className="w-1.5 h-1.5 rounded-full bg-lens-teal shrink-0 mt-2" />
              <div className="flex-1">{renderInlineMarkdown(item.text, onCitationClick)}</div>
            </li>
          ))}
        </ul>
      );
      continue;
    }

    // 7. Ordered List: 1. item
    if (line.match(/^(\s*)(\d+)\.\s+(.+)$/)) {
      const listItems: { num: string; text: string }[] = [];
      while (lineIdx < rawLines.length) {
        const itemMatch = rawLines[lineIdx].match(/^(\s*)(\d+)\.\s+(.+)$/);
        if (itemMatch) {
          listItems.push({
            num: itemMatch[2],
            text: itemMatch[3],
          });
          lineIdx++;
        } else if (rawLines[lineIdx].trim() === "") {
          if (lineIdx + 1 < rawLines.length && rawLines[lineIdx + 1].match(/^(\s*)(\d+)\.\s+(.+)$/)) {
            lineIdx++;
          } else {
            break;
          }
        } else {
          break;
        }
      }

      elements.push(
        <ol key={`ol-${elemKey++}`} className="my-2 space-y-1.5 pl-1">
          {listItems.map((item, idx) => (
            <li
              key={idx}
              className="flex items-start gap-2 text-xs md:text-sm text-ink leading-relaxed"
            >
              <span className="font-mono text-xs font-bold text-lens-teal shrink-0 mt-0.5 min-w-[1.25rem]">
                {item.num}.
              </span>
              <div className="flex-1">{renderInlineMarkdown(item.text, onCitationClick)}</div>
            </li>
          ))}
        </ol>
      );
      continue;
    }

    // 8. Empty lines
    if (line.trim() === "") {
      lineIdx++;
      continue;
    }

    // 9. Standard Paragraph
    const paraLines: string[] = [];
    while (
      lineIdx < rawLines.length &&
      rawLines[lineIdx].trim() !== "" &&
      !rawLines[lineIdx].trim().startsWith("```") &&
      !rawLines[lineIdx].trim().startsWith("#") &&
      !rawLines[lineIdx].trim().startsWith(">") &&
      !rawLines[lineIdx].trim().startsWith("|") &&
      !rawLines[lineIdx].match(/^(\s*)([-*+]|\d+\.)\s+/) &&
      !rawLines[lineIdx].trim().match(/^(-{3,}|\*{3,}|_{3,})$/)
    ) {
      paraLines.push(rawLines[lineIdx]);
      lineIdx++;
    }

    if (paraLines.length > 0) {
      elements.push(
        <div key={`p-${elemKey++}`} className="text-xs md:text-sm text-ink leading-relaxed my-1.5">
          {paraLines.map((pl, pIdx) => (
            <React.Fragment key={pIdx}>
              {pIdx > 0 && <br />}
              {renderInlineMarkdown(pl, onCitationClick)}
            </React.Fragment>
          ))}
        </div>
      );
    }
  }

  return <div className={`font-sans ${className}`}>{elements}</div>;
}
