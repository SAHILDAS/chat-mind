export type Strategy = "none" | "window" | "summary" | "semantic";
export type Provider = "mock" | "ollama";
export type Category = "preference" | "fact" | "project" | "other";

export interface Conversation {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}
export interface Settings {
  memory_strategy: Strategy;
  window_turns: number;
  context_window: number;
  top_k: number;
  similarity_threshold: number;
  shared_memory_enabled: boolean;
  provider: Provider;
}
export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  created_at: string;
}
export interface Memory {
  id: string;
  conversation_id: string;
  category: Category;
  content: string;
  embedding_model: string;
  created_at: string;
  shared_at: string | null;
}
export interface Summary {
  conversations: number;
  messages: number;
  memories: number;
  shared_memories: number;
  inspected_turns: number;
  retrieved_memories: number;
  average_retrieved_memories: number | null;
  by_strategy: Partial<Record<Strategy, { turns: number; average_utilization: number }>>;
  average_input_tokens: number | null;
  average_generation_ms: number | null;
}
export interface ContextEntry {
  kind: "system" | "current" | "history" | "memory" | "summary";
  role: string;
  source_id: string | null;
  content: string;
  score: number | null;
  estimated_tokens: number;
}
export interface ContextReport {
  strategy: Strategy;
  provider: Provider;
  context_window: number;
  estimated_input_tokens: number;
  input_budget: number;
  reserved_output_tokens: number;
  safety_margin: number;
  utilization: number;
  generation_ms?: number;
  retrieval_backend?: "pgvector" | "python" | null;
  entries: ContextEntry[];
  excluded: { kind: string; source_id: string; reason: string }[];
  warnings: string[];
}

export interface Turn {
  user: Message;
  assistant: Message;
  provider: Provider;
  simulated: boolean;
}

const base = "/api/v1";

async function check(response: Response) {
  if (response.ok) return;
  const body = await response.json().catch(() => null);
  const detail = typeof body?.detail === "string" ? body.detail : null;
  throw new Error(detail ?? `Request failed (${response.status}).`);
}

export async function request<T>(
  path: string,
  method = "GET",
  body?: object,
): Promise<T> {
  const response = await fetch(base + path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  await check(response);
  return response.status === 204 ? undefined as T : response.json();
}

export async function listAll<T>(path: string): Promise<T[]> {
  const rows: T[] = [];
  for (let offset = 0; ; offset += 100) {
    const page = await request<T[]>(`${path}?limit=100&offset=${offset}`);
    rows.push(...page);
    if (page.length < 100) return rows;
  }
}

export async function streamMessage(
  conversationId: string,
  content: string,
  signal: AbortSignal,
  onDelta: (text: string) => void,
): Promise<Turn> {
  const response = await fetch(`${base}/conversations/${conversationId}/messages/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ content }),
    signal,
  });
  await check(response);
  if (!response.body) throw new Error("The response stream is unavailable.");
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let pending = "";
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      pending += value;
      const frames = pending.split("\n\n");
      pending = frames.pop() ?? "";
      for (const frame of frames) {
        const [event, data] = frame.split("\n");
        if (!data?.startsWith("data: ")) continue;
        const payload = JSON.parse(data.slice(6));
        if (event === "event: delta") onDelta(payload.text);
        if (event === "event: complete") return payload as Turn;
        if (event === "event: error") throw new Error(payload.detail);
      }
    }
  } finally {
    await reader.cancel().catch(() => undefined);
    reader.releaseLock();
  }
  throw new Error("The response stream ended before the turn was confirmed.");
}

export interface Comparison {
  simulated: boolean;
  embedding_model: string;
  provider: Provider;
  results: {
    reply: string;
    context: ContextReport;
    expected_fact_found: boolean | null;
    estimated_api_cost: number | null;
  }[];
}

export interface EvaluationMetrics {
  cases: number;
  recall_scored: number;
  exact_recall_accuracy: number | null;
  expected_fact_inclusion: number | null;
  retrieval_precision: number | null;
  retrieval_recall: number | null;
  returned_memories: number;
  isolation_violations: number;
  budget_violations: number;
  irrelevant_retrievals: number;
  expected_rejections: number;
  unexpected_outcomes: number;
  average_input_tokens: number | null;
  average_generation_ms: number | null;
  token_savings_vs_none: number;
}

export interface EvaluationResult {
  case_id: string;
  category: string;
  strategy: Strategy;
  expected: string | null;
  relevant: string[];
  retrieved: string[];
  forbidden_retrieved: string[];
  required_rejection: boolean;
  rejected: boolean;
  budget_violation: boolean;
  reply: string | null;
  recall_match: boolean | null;
}

export interface Evaluation {
  id: string;
  created_at: string;
  dataset_version: string;
  dataset_digest: string;
  embedding_model: string;
  provider: string;
  case_count: number;
  metrics: Record<Strategy, EvaluationMetrics>;
  results: EvaluationResult[];
}
