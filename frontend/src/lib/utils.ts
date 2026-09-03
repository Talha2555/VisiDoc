import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatUserFacingError(err: string): string {
  if (!err) return "An unknown error occurred during ingestion.";
  const lower = err.toLowerCase();
  
  if (
    lower.includes("failed to open") ||
    lower.includes("filedataerror") ||
    lower.includes("cannot open") ||
    lower.includes("could not open") ||
    lower.includes("invalid file") ||
    lower.includes("corrupt") ||
    lower.includes("bad zip")
  ) {
    const isPdf = lower.includes(".pdf") || lower.includes("pdf");
    const isAudio = lower.includes(".mp3") || lower.includes(".wav") || lower.includes("audio");
    const isVideo = lower.includes(".mp4") || lower.includes(".mov") || lower.includes("video");
    const isImage = lower.includes("image") || lower.includes(".png") || lower.includes(".jpg");
    const typeLabel = isPdf ? "PDF" : isAudio ? "audio" : isVideo ? "video" : isImage ? "image" : "document";
    return `This ${typeLabel} file could not be read. Please check that it's a valid, non-corrupted ${typeLabel} file and try uploading again.`;
  }
  if (lower.includes("password") || lower.includes("encrypted")) {
    return "This document is password-protected or encrypted. Please remove password protection and try uploading again.";
  }
  if (lower.includes("extraction failed") || lower.includes("no chunks") || lower.includes("empty summary") || lower.includes("no usable")) {
    return "This document did not yield any readable text or visual content. Please verify that the file contains extractable content and try again.";
  }
  if (lower.includes("transcription") || lower.includes("ffmpeg") || lower.includes("whisper")) {
    return "Audio transcription was unable to process the spoken track. Please check that the audio is clear and in a supported format.";
  }
  if (lower.includes("keyframe") || lower.includes("opencv")) {
    return "Video processing was unable to decode the video stream. Please verify that the video is in a standard format.";
  }
  if (lower.includes("ocr") || lower.includes("tesseract")) {
    return "Text recognition (OCR) encountered an issue processing embedded images.";
  }
  if (lower.includes("figure vision") || lower.includes("vision analysis") || lower.includes("vision failed")) {
    return "Visual AI analysis was unable to process one or more figures or diagrams.";
  }
  if (lower.includes("429") || lower.includes("resource_exhausted") || lower.includes("rate limit") || lower.includes("quota")) {
    return "AI service rate limit reached during ingestion. Please click 'Retry Ingestion' to resume.";
  }
  if (lower.includes("out of sync") || lower.includes("vector search index")) {
    return "The indexed content for this document is out of sync. Please click 'Retry Ingestion' to re-index it.";
  }
  
  // Strip any internal filesystem paths like data/uploads/... or C:\... or /app/...
  const clean = err.replace(/['"][^'"]*(?:uploads|app|data|\/|\\)[^'"]*['"]/g, "").trim();
  if (clean && clean.length < 120 && !clean.toLowerCase().includes("traceback") && !clean.toLowerCase().includes("exception")) {
    return clean;
  }
  return "An unexpected error occurred while processing this document. Please try uploading again.";
}
