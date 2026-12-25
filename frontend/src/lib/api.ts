import { fileSchema, idSchema, loginSchema, questionSchema, registerSchema,
  sessionTitleSchema, shareEmailSchema, validationMessage } from "./validation";
import { websiteConfigSchema } from "./validation";
import type { z } from "zod";

export type User = { id: string; email: string; display_name: string; created_at: string };
export type DocumentRecord = { id: string; filename: string; file_type: string; processing_status: string };
export type Source = { document_id: string; filename: string; page_number: number | null; section: string; chunk_id: number; excerpt: string };
export type Answer = { answer: string; found_in_documents: boolean; sources: Source[]; session_id: string };
export type ChatMessage = { role: "user" | "assistant"; content: string; created_at: string; sources: Source[] };
export type ChatSession = { id: string; title: string; created_at: string; message_count: number;
  view_only: boolean; owner_name: string | null };
export type SharedUser = { id: string; email: string; display_name: string };
export type WebsiteConfig = z.input<typeof websiteConfigSchema>;
export type WebsiteIntegration = Omit<WebsiteConfig, "logo_url"> & { logo_url: string | null;
  id: string; document_access_mode: "selected" | "all_owner"; document_ids: string[];
  accessible_document_count: number; created_at: string;
  updated_at: string; conversations: number; input_tokens: number; output_tokens: number };
export type WebsiteCreated = WebsiteIntegration & { api_key: string };
export type WebsiteConversation = { id: string; created_at: string; message_count: number };
export type AnalyticsDocument = DocumentRecord & { uploaded_at: string; chunk_count: number; page_count: number; section_count: number };
export type Analytics = {
  summary: { documents: number; chunks: number; pages: number; questions: number;
    conversations: number; input_tokens: number; output_tokens: number };
  file_types: { name: string; count: number }[];
  uploads: { date: string; count: number }[];
  documents: AnalyticsDocument[];
  graph: { nodes: { id: string; label: string; kind: "document" | "section"; weight: number }[];
           edges: { source: string; target: string }[] };
};

export const apiBase = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

function csrfToken(): string {
  if (typeof document === "undefined") return "";
  const cookie = document.cookie.split("; ").find(value => value.startsWith("lumio_csrf="));
  return cookie ? decodeURIComponent(cookie.slice("lumio_csrf=".length)) : "";
}

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const method = init.method ?? "GET";
  const headers = new Headers(init.headers);
  if (!["GET", "HEAD"].includes(method) && !["/auth/login", "/auth/register"].includes(path)) {
    headers.set("X-CSRF-Token", csrfToken());
  }
  const response = await fetch(`${apiBase}${path}`, { ...init, headers, credentials: "include", cache: "no-store" });
  if (response.status === 204) return undefined as T;
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401 && typeof window !== "undefined") window.dispatchEvent(new Event("lumio-unauthorized"));
    const fields = body?.error?.fields?.map((item: { message: string }) => item.message).join(" · ");
    throw new Error(fields || body?.error?.message || `Request failed (${response.status})`);
  }
  return body as T;
}

function json<T>(path: string, method: string, value?: unknown): Promise<T> {
  return call<T>(path, { method, headers: { "Content-Type": "application/json" },
    body: value === undefined ? undefined : JSON.stringify(value) });
}

export const api = {
  health: () => call<{ status: string }>("/health"),
  me: () => call<User>("/auth/me"),
  register: (value: { display_name: string; email: string; password: string }) =>
    json<User>("/auth/register", "POST", registerSchema.parse(value)),
  login: (value: { email: string; password: string }) =>
    json<User>("/auth/login", "POST", loginSchema.parse(value)),
  logout: () => json<void>("/auth/logout", "POST"),
  documents: () => call<DocumentRecord[]>("/documents"),
  analytics: () => call<Analytics>("/analytics"),
  sessions: () => call<ChatSession[]>("/sessions"),
  session: (id: string) => call<ChatSession>(`/sessions/${idSchema.parse(id)}`),
  messages: (id: string) => call<ChatMessage[]>(`/sessions/${idSchema.parse(id)}/messages`),
  renameSession: (id: string, title: string) => {
    const checked = sessionTitleSchema.safeParse(title);
    if (!checked.success) throw new Error(validationMessage(checked.error));
    return json<ChatSession>(`/sessions/${idSchema.parse(id)}`, "PATCH", { title: checked.data });
  },
  deleteSession: (id: string) => call<void>(`/sessions/${idSchema.parse(id)}`, { method: "DELETE" }),
  shares: (id: string) => call<SharedUser[]>(`/sessions/${idSchema.parse(id)}/shares`),
  shareSession: (id: string, email: string) => {
    const checked = shareEmailSchema.safeParse(email);
    if (!checked.success) throw new Error(validationMessage(checked.error));
    return json<SharedUser>(`/sessions/${idSchema.parse(id)}/shares`, "POST", { email: checked.data });
  },
  revokeShare: (id: string, userId: string) => call<void>(
    `/sessions/${idSchema.parse(id)}/shares/${idSchema.parse(userId)}`, { method: "DELETE" }),
  integrations: () => call<WebsiteIntegration[]>("/integrations"),
  integration: (id: string) => call<WebsiteIntegration>(`/integrations/${idSchema.parse(id)}`),
  createIntegration: (config: WebsiteConfig) => {
    const checked = websiteConfigSchema.safeParse(config);
    if (!checked.success) throw new Error(validationMessage(checked.error));
    return json<WebsiteCreated>("/integrations", "POST", checked.data);
  },
  updateIntegration: (id: string, config: WebsiteConfig) => {
    const checked = websiteConfigSchema.safeParse(config);
    if (!checked.success) throw new Error(validationMessage(checked.error));
    return json<WebsiteIntegration>(`/integrations/${idSchema.parse(id)}`, "PUT", checked.data);
  },
  assignIntegrationDocuments: (id: string, ids: string[]) => json<WebsiteIntegration>(
    `/integrations/${idSchema.parse(id)}/documents`, "PUT", { document_ids: ids.map(value => idSchema.parse(value)) }),
  revokeIntegration: (id: string) => call<void>(`/integrations/${idSchema.parse(id)}`, { method: "DELETE" }),
  rotateIntegrationKey: (id: string) => json<{ api_key: string }>(
    `/integrations/${idSchema.parse(id)}/rotate-key`, "POST"),
  integrationConversations: (id: string) => call<WebsiteConversation[]>(
    `/integrations/${idSchema.parse(id)}/conversations`),
  integrationMessages: (id: string, conversationId: string) => call<ChatMessage[]>(
    `/integrations/${idSchema.parse(id)}/conversations/${idSchema.parse(conversationId)}/messages`),
  upload: (file: File) => { const checked = fileSchema.safeParse(file);
    if (!checked.success) throw new Error(validationMessage(checked.error));
    const data = new FormData(); data.append("file", checked.data);
    return call<DocumentRecord>("/documents/upload", { method: "POST", body: data }); },
  remove: (id: string) => call<void>(`/documents/${idSchema.parse(id)}`, { method: "DELETE" }),
  ask: (question: string, session_id?: string) => {
    const checked = questionSchema.safeParse(question);
    if (!checked.success) throw new Error(validationMessage(checked.error));
    return json<Answer>("/ask", "POST", {
      question: checked.data, session_id: session_id ? idSchema.parse(session_id) : null });
  },
};
