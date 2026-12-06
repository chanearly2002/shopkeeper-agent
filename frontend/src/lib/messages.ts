/**
 * 消息状态的纯函数
 * applyEvent 把一条 SSE 事件应用到助手消息上；实时对话时逐条应用后端推来的事件，
 * 恢复历史会话时逐条“回放”后端保存的事件，两条路径共用同一套逻辑，恢复出来的样子与当时一致
 */
import { summarizeResult } from "./format";
import type { AgentEvent, ChatMessage, SessionDetail, StepState } from "../types/agent";

export function makeId() {
  return crypto.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function upsertStep(steps: StepState[] = [], event: Extract<AgentEvent, { type: "progress" }>) {
  const previous = steps.find((item) => item.step === event.step);
  const next = steps.filter((item) => item.step !== event.step);
  next.push({
    step: event.step,
    status: event.status,
    updatedAt: Date.now(),
    // 同一步骤再次进入 running 说明它在循环中被重复执行（例如 SQL 校验-修正）
    runs: (previous?.runs ?? 0) + (event.status === "running" ? 1 : 0),
    // 新一轮执行开始时清掉上一轮的说明
    detail: event.status === "running" ? undefined : event.detail ?? previous?.detail,
  });
  return next;
}

/** 把一条事件应用到助手消息上；query 是用户这次的原话（判断改写是否与原话相同） */
export function applyEvent(message: ChatMessage, event: AgentEvent, query: string): ChatMessage {
  if (event.type === "progress") {
    return {
      ...message,
      content: event.status === "running" ? `正在执行：${event.step}` : message.content,
      steps: upsertStep(message.steps, event),
    };
  }

  if (event.type === "rewrite") {
    // 改写结果与原话相同（首轮或新话题）时不展示，避免重复
    const changed = event.standalone_question.trim() !== query.trim();
    return {
      ...message,
      rewrite: changed
        ? { standaloneQuestion: event.standalone_question, intent: event.intent }
        : undefined,
    };
  }

  if (event.type === "clarify") {
    return {
      ...message,
      status: "done",
      content: event.question,
      clarify: { question: event.question, options: event.options ?? [] },
    };
  }

  if (event.type === "answer") {
    return { ...message, status: "done", content: event.text };
  }

  if (event.type === "result") {
    return {
      ...message,
      status: "done",
      content: summarizeResult(event.data),
      result: event.data,
      resultMeta: {
        sql: event.sql,
        truncated: event.truncated,
        maxRows: event.max_rows,
        savedTruncated: event.saved_truncated,
      },
    };
  }

  if (event.type === "error") {
    return {
      ...message,
      status: "error",
      content: "这次查询没有成功。",
      error: event.message,
    };
  }

  // session 事件和未知事件类型（后端新增而前端尚未支持）不改变消息
  return message;
}

/**
 * 把保存的会话记录恢复成消息列表
 * 返回消息和待回答反问所在的消息 id（会话停在反问处时，最后一个反问卡片仍可回答）
 */
export function restoreMessages(detail: SessionDetail): {
  messages: ChatMessage[];
  pendingClarifyId: string | null;
} {
  const messages: ChatMessage[] = [];
  let lastClarifyId: string | null = null;
  for (const exchange of detail.exchanges) {
    const createdAt = Date.parse(exchange.created_at) || Date.now();
    messages.push({
      id: makeId(),
      role: "user",
      content: exchange.user_text,
      createdAt,
    });
    const initial: ChatMessage = {
      id: makeId(),
      role: "assistant",
      content: "这次请求没有返回结果。",
      createdAt,
      status: "done",
      steps: [],
    };
    const assistant = exchange.events.reduce(
      (message, event) => applyEvent(message, event, exchange.user_text),
      initial,
    );
    // 历史里的反问先都标成已回答；如果会话确实停在最后一个反问处，下面再打开它
    if (assistant.clarify) {
      assistant.clarify = { ...assistant.clarify, answered: true };
      lastClarifyId = assistant.id;
    } else {
      lastClarifyId = null;
    }
    messages.push(assistant);
  }

  const pendingClarifyId = detail.pending_clarify && lastClarifyId ? lastClarifyId : null;
  if (pendingClarifyId) {
    const target = messages.find((message) => message.id === pendingClarifyId);
    if (target?.clarify) {
      target.clarify = { ...target.clarify, answered: false };
    }
  }
  return { messages, pendingClarifyId };
}
