/**
 * 智能体接口客户端
 * 封装后端 /api/query SSE 流式接口请求与事件解析逻辑，请求带上会话 id 以支持多轮追问；
 * 以及历史会话的列表、恢复和删除接口（/api/sessions）
 */
import type { AgentEvent, SessionDetail, SessionSummary } from "../types/agent";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "") ?? "";

type QueryOptions = {
  /** 会话 id；不传时后端新建会话，并在第一条 session 事件中返回 */
  threadId?: string | null;
  /** 回答上一条反问时传入，后端从暂停处继续，而不是开始新的一轮 */
  resume?: string;
  signal?: AbortSignal;
  onEvent: (event: AgentEvent) => void;
};

export async function streamQuery(query: string, options: QueryOptions) {
  const response = await fetch(`${API_BASE_URL}/api/query`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    },
    body: JSON.stringify({
      query,
      ...(options.threadId ? { thread_id: options.threadId } : {}),
      ...(options.resume !== undefined ? { resume: options.resume } : {}),
    }),
    signal: options.signal,
  });

  if (!response.ok) {
    throw new Error(`接口请求失败：HTTP ${response.status}`);
  }

  if (!response.body) {
    throw new Error("浏览器未返回可读取的流式响应。");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const chunks = buffer.split(/\n\n/);
    buffer = chunks.pop() ?? "";

    for (const chunk of chunks) {
      const event = parseSseChunk(chunk);
      if (event) {
        options.onEvent(event);
      }
    }
  }

  buffer += decoder.decode();
  const tail = parseSseChunk(buffer);
  if (tail) {
    options.onEvent(tail);
  }
}

function parseSseChunk(chunk: string): AgentEvent | null {
  const payload = chunk
    .split("\n")
    .filter((line) => line.startsWith("data:"))
    .map((line) => line.replace(/^data:\s?/, ""))
    .join("\n")
    .trim();

  if (!payload) return null;

  try {
    return JSON.parse(payload) as AgentEvent;
  } catch {
    return {
      type: "error",
      message: `无法解析后端事件：${payload}`,
    };
  }
}

/** 历史会话列表，按最近使用排序 */
export async function listSessions(): Promise<SessionSummary[]> {
  const response = await fetch(`${API_BASE_URL}/api/sessions`);
  if (!response.ok) {
    throw new Error(`读取历史会话失败：HTTP ${response.status}`);
  }
  const body = (await response.json()) as { sessions: SessionSummary[] };
  return body.sessions;
}

/** 读取一个会话的全部记录；会话不存在（已删除或换了数据库文件）时返回 null */
export async function getSession(threadId: string): Promise<SessionDetail | null> {
  const response = await fetch(`${API_BASE_URL}/api/sessions/${encodeURIComponent(threadId)}`);
  if (response.status === 404) return null;
  if (!response.ok) {
    throw new Error(`读取会话失败：HTTP ${response.status}`);
  }
  return (await response.json()) as SessionDetail;
}

/** 删除一个会话（展示记录和检查点一起删除） */
export async function deleteSession(threadId: string): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/api/sessions/${encodeURIComponent(threadId)}`, {
    method: "DELETE",
  });
  if (!response.ok) {
    throw new Error(`删除会话失败：HTTP ${response.status}`);
  }
}
