const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface DocumentItem {
  id: string;
  filename: string;
  status: "uploaded" | "processing" | "ready" | "failed";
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
  status: string;
  created_at: string | null;
  steps: ProcessingStep[];
}

export interface UserProfile {
  id: string;
  email: string;
  is_active: boolean;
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
}

export const api = new ApiClient();
