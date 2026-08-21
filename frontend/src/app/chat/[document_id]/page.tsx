"use client";

import { useEffect } from "react";
import { useParams, useRouter } from "next/navigation";
import { RotateCw } from "lucide-react";

export default function ChatRedirectPage() {
  const params = useParams();
  const router = useRouter();

  const documentId =
    typeof params?.document_id === "string"
      ? params.document_id
      : Array.isArray(params?.document_id)
      ? params.document_id[0]
      : "";

  useEffect(() => {
    if (documentId) {
      router.replace(`/?doc=${documentId}`);
    } else {
      router.replace("/");
    }
  }, [documentId, router]);

  return (
    <div className="flex-1 flex flex-col items-center justify-center min-h-screen bg-cotton p-6">
      <div className="flex items-center gap-3 text-ink-muted">
        <RotateCw className="w-5 h-5 animate-spin text-lens-teal" />
        <span className="font-mono text-sm">Opening research workspace...</span>
      </div>
    </div>
  );
}
