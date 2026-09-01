const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface DocumentItem {
  id: string;
  filename: string;
  modality?: "pdf" | "audio" | "video" | "image" | string;
  status: "uploaded" | "processing" | "ready" | "partial" | "failed" | string;
  error_details?: string[] | null;
  created_at: string | null;
}

export interface ProcessingStep {
  step: string;
  status: string;
  details?: string | null;
  updated_at?: string | null;
}

export interface DocumentStatusResponse {
  document_id: string;
  filename: string;
  modality?: "pdf" | "audio" | "video" | "image" | string;
  status: "uploaded" | "processing" | "ready" | "partial" | "failed" | string;
  error_details?: string[] | null;
  suggested_queries?: string[] | null;
  created_at: string | null;
  steps: ProcessingStep[];
}


export interface UserProfile {
  id: string;
  email: string;
  is_active: boolean;
}

export interface ChatRequest {
  document_id?: string;
  document_ids?: string[];
  query: string;
  bypass_cache?: boolean;
}

export interface ChatResponse {
  answer: string;
  citations: string[];
  retrieved_contexts: string[];
}

export interface ChatMessage {
  id: string;
  role: "user" | "ai";
  content: string;
  citations?: string[];
  retrieved_contexts?: string[];
  timestamp: string;
  isError?: boolean;
}

class ApiClient {
  private getHeaders(contentType: string | null = "application/json"): HeadersInit {
    const headers: Record<string, string> = {};
    if (contentType) {
      headers["Content-Type"] = contentType;
    }
    if (typeof window !== "undefined") {
      const token = localStorage.getItem("visidoc_token");
      if (token) {
        headers["Authorization"] = `Bearer ${token}`;
      }
    }
    return headers;
  }

  async login(formData: URLSearchParams): Promise<{ access_token: string; token_type: string }> {
    const res = await fetch(`${API_BASE_URL}/api/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: formData.toString(),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Login failed" }));
      throw new Error(err.detail || "Authentication error");
    }
    return res.json();
  }

  async register(email: string, password: string): Promise<UserProfile> {
    const res = await fetch(`${API_BASE_URL}/api/auth/register`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Registration failed" }));
      throw new Error(err.detail || "Registration error");
    }
    return res.json();
  }

  async getProfile(): Promise<UserProfile> {
    const res = await fetch(`${API_BASE_URL}/api/auth/profile`, {
      method: "GET",
      headers: this.getHeaders(),
    });
    if (!res.ok) {
      throw new Error("Unauthorized");
    }
    return res.json();
  }

  async listDocuments(): Promise<DocumentItem[]> {
    const res = await fetch(`${API_BASE_URL}/api/upload/documents`, {
      method: "GET",
      headers: this.getHeaders(),
    });
    if (!res.ok) {
      if (res.status === 401) throw new Error("Unauthorized");
      throw new Error("Failed to load documents");
    }
    return res.json();
  }

  async getDocumentStatus(documentId: string): Promise<DocumentStatusResponse> {
    const res = await fetch(`${API_BASE_URL}/api/upload/status/${documentId}`, {
      method: "GET",
      headers: this.getHeaders(),
    });
    if (!res.ok) {
      if (res.status === 401) throw new Error("Session expired. Please log in again.");
      if (res.status === 404) throw new Error("Document not found.");
      throw new Error("Failed to fetch document status");
    }
    return res.json();
  }

  async uploadFile(file: File): Promise<{ message: string; document_id: string }> {
    const formData = new FormData();
    formData.append("file", file);

    const headers: Record<string, string> = {};
    if (typeof window !== "undefined") {
      const token = localStorage.getItem("visidoc_token");
      if (token) {
        headers["Authorization"] = `Bearer ${token}`;
      }
    }

    const res = await fetch(`${API_BASE_URL}/api/upload/`, {
      method: "POST",
      headers,
      body: formData,
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Upload failed" }));
      throw new Error(err.detail || "Upload error");
    }
    return res.json();
  }

  async sendMessage(
    docIdOrIds: string | string[],
    query: string,
    bypassCache: boolean = false
  ): Promise<ChatResponse> {
    const isMulti = Array.isArray(docIdOrIds);
    const bodyPayload = isMulti
      ? { document_ids: docIdOrIds, query, bypass_cache: bypassCache }
      : { document_id: docIdOrIds, query, bypass_cache: bypassCache };

    const res = await fetch(`${API_BASE_URL}/api/chat/`, {
      method: "POST",
      headers: this.getHeaders(),
      body: JSON.stringify(bodyPayload),
    });

    if (!res.ok) {
      if (res.status === 401) {
        throw new Error("Session expired. Please log in again.");
      }
      if (res.status === 404) {
        throw new Error("Document not found or you do not have permission to access it.");
      }
      if (res.status === 400) {
        const err = await res.json().catch(() => ({ detail: "Document is not ready for querying." }));
        throw new Error(err.detail || "Document is not ready for querying.");
      }
      const err = await res.json().catch(() => ({ detail: "Failed to generate answer" }));
      throw new Error(err.detail || `Server error (${res.status}): Failed to generate answer.`);
    }

    return res.json();
  }

  async retryDocumentProcessing(documentId: string): Promise<{ message: string; document_id: string; status: string }> {
    const res = await fetch(`${API_BASE_URL}/api/upload/retry/${documentId}`, {
      method: "POST",
      headers: this.getHeaders(),
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Failed to retry processing" }));
      throw new Error(err.detail || "Failed to retry document processing.");
    }
    return res.json();
  }

  async renameDocument(documentId: string, filename: string): Promise<{ message: string; document_id: string; filename: string; status: string }> {
    const res = await fetch(`${API_BASE_URL}/api/upload/documents/${documentId}`, {
      method: "PATCH",
      headers: this.getHeaders(),
      body: JSON.stringify({ filename }),
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Failed to rename document" }));
      throw new Error(err.detail || "Failed to rename document.");
    }
    return res.json();
  }

  async deleteDocument(documentId: string): Promise<{ message: string; document_id: string }> {
    const res = await fetch(`${API_BASE_URL}/api/upload/documents/${documentId}`, {
      method: "DELETE",
      headers: this.getHeaders(),
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Failed to delete document" }));
      throw new Error(err.detail || "Failed to delete document.");
    }
    return res.json();
  }

  async getChatHistory(docIdOrIds: string | string[]): Promise<ChatMessage[]> {
    const isMulti = Array.isArray(docIdOrIds);
    const url = isMulti
      ? `${API_BASE_URL}/api/chat/history?document_ids=${docIdOrIds.join(",")}`
      : `${API_BASE_URL}/api/chat/history/${docIdOrIds}`;

    const res = await fetch(url, {
      method: "GET",
      headers: this.getHeaders(),
    });

    if (!res.ok) {
      if (res.status === 401) throw new Error("Unauthorized");
      if (res.status === 404) return [];
      throw new Error("Failed to fetch chat history");
    }

    const data = await res.json();
    return data.map((msg: { id: string; role: "user" | "ai"; content: string; citations?: string[]; created_at?: string | null }) => ({
      id: msg.id,
      role: msg.role,
      content: msg.content,
      citations: msg.citations || [],
      retrieved_contexts: [],
      timestamp: msg.created_at
        ? new Date(msg.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
        : "",
    }));
  }

  async fetchDocumentPageBlob(documentId: string, pageNumber: number, highlight?: string): Promise<Blob> {
    const url = new URL(`${API_BASE_URL}/api/upload/documents/${documentId}/pages/${pageNumber}`);
    if (highlight) {
      url.searchParams.set("highlight", highlight);
    }
    const res = await fetch(url.toString(), {
      headers: this.getHeaders(null),
    });

    if (!res.ok) {
      throw new Error(`Failed to load PDF page ${pageNumber}`);
    }
    return await res.blob();
  }

  async shareConversation(sessionId: string): Promise<{ share_token: string; share_url: string }> {
    const res = await fetch(`${API_BASE_URL}/api/chat/${sessionId}/share`, {
      method: "POST",
      headers: this.getHeaders(),
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Failed to generate share link" }));
      throw new Error(err.detail || "Failed to generate share link.");
    }
    return res.json();
  }

  async getSharedConversation(shareToken: string): Promise<SharedConversationData> {
    const res = await fetch(`${API_BASE_URL}/api/chat/shared/${shareToken}`, {
      method: "GET",
      headers: { "Content-Type": "application/json" },
    });

    if (!res.ok) {
      if (res.status === 404) {
        throw new Error("Shared conversation not found or link has expired.");
      }
      const err = await res.json().catch(() => ({ detail: "Failed to load shared conversation" }));
      throw new Error(err.detail || "Failed to load shared conversation.");
    }

    const data = await res.json();
    return {
      share_token: data.share_token,
      documents: data.documents || [],
      messages: (data.messages || []).map((msg: { id: string; role: "user" | "ai"; content: string; citations?: string[]; created_at?: string | null }) => ({
        id: msg.id,
        role: msg.role,
        content: msg.content,
        citations: msg.citations || [],
        retrieved_contexts: [],
        timestamp: msg.created_at
          ? new Date(msg.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
          : "",
      })),
      created_at: data.created_at,
    };
  }
}

export interface SharedDocumentItem {
  id: string;
  filename: string;
  modality?: string;
}

export interface SharedConversationData {
  share_token: string;
  documents: SharedDocumentItem[];
  messages: ChatMessage[];
  created_at?: string | null;
}

export const api = new ApiClient();

