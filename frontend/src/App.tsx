/**
 * 前端应用主组件
 * 负责聊天会话状态、SSE 事件消费和整体页面布局
 * 同一会话的请求都带上后端返回的 thread_id，追问由后端结合上文改写成独立问题
 * 后端反问时（clarify 事件）记下待回答的消息，下一次发送作为 resume 回答它，会话从暂停处继续
 * 会话保存在后端的 SQLite 里：左侧列出历史会话，点击即可恢复；浏览器记住当前会话 id，刷新页面后自动恢复
 */
import {
  Activity,
  BarChart3,
  Eraser,
  History,
  Leaf,
  MessagesSquare,
  MessageSquarePlus,
  Server,
  Trash2,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Composer } from "./components/Composer";
import { EmptyState } from "./components/EmptyState";
import { MessageBubble } from "./components/MessageBubble";
import { deleteSession, getSession, listSessions, streamQuery } from "./lib/agentApi";
import { cn, formatSessionTime } from "./lib/format";
import { applyEvent, makeId, restoreMessages } from "./lib/messages";
import type { AgentEvent, ChatMessage, SessionSummary } from "./types/agent";

const examples = [
  "2025 年各大区的支付金额，按从高到低排序",
  "2025 年 618 大促期间各一级类目的支付金额和件单价",
  "2025 年每个月的退款率是多少",
  "对比 2024 年和 2025 年双 11 当天的支付买家数和客单价",
];

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "Vite /api proxy";

// 浏览器记住当前会话 id，刷新页面后自动恢复；隐私模式等读写失败时忽略，只是不能自动恢复
const THREAD_KEY = "shopkeeper.threadId";

function rememberThread(threadId: string | null) {
  try {
    if (threadId) localStorage.setItem(THREAD_KEY, threadId);
    else localStorage.removeItem(THREAD_KEY);
  } catch {
    // 忽略
  }
}

function recalledThread(): string | null {
  try {
    return localStorage.getItem(THREAD_KEY);
  } catch {
    return null;
  }
}

export default function App() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [activeController, setActiveController] = useState<AbortController | null>(null);
  // 当前会话 id：首轮由后端生成并通过 session 事件返回，之后的追问都带上它
  const [threadId, setThreadId] = useState<string | null>(null);
  // 待回答的反问所在的消息 id；不为空时，下一次发送作为对反问的回答（resume）
  const [pendingClarifyId, setPendingClarifyId] = useState<string | null>(null);
  // 历史会话列表；读取失败时只在列表区域提示，不影响提问
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [sessionsError, setSessionsError] = useState<string | null>(null);
  const [loadingSession, setLoadingSession] = useState(false);
  const scrollRef = useRef<HTMLDivElement | null>(null);

  const isStreaming = Boolean(activeController);
  const canSubmit = draft.trim().length > 0 && !isStreaming;

  const completedCount = useMemo(
    () => messages.filter((message) => message.role === "assistant" && message.status === "done").length,
    [messages],
  );

  const refreshSessions = async () => {
    try {
      setSessions(await listSessions());
      setSessionsError(null);
    } catch (error) {
      setSessionsError(error instanceof Error ? error.message : String(error));
    }
  };

  // 恢复一个历史会话：回放保存的事件，得到与当时一致的消息；会话不存在时回到空白页
  const openSession = async (id: string) => {
    if (activeController || loadingSession) return;
    setLoadingSession(true);
    try {
      const detail = await getSession(id);
      if (!detail) {
        rememberThread(null);
        setThreadId(null);
        setMessages([]);
        setPendingClarifyId(null);
        void refreshSessions();
        return;
      }
      const restored = restoreMessages(detail);
      setMessages(restored.messages);
      setPendingClarifyId(restored.pendingClarifyId);
      setThreadId(id);
      rememberThread(id);
      setDraft("");
    } catch (error) {
      setSessionsError(error instanceof Error ? error.message : String(error));
    } finally {
      setLoadingSession(false);
    }
  };

  // 页面加载时读取历史会话列表，并恢复上次打开的会话
  useEffect(() => {
    void refreshSessions();
    const saved = recalledThread();
    if (saved) void openSession(saved);
  }, []);

  useEffect(() => {
    scrollRef.current?.scrollTo({
      top: scrollRef.current.scrollHeight,
      behavior: "smooth",
    });
  }, [messages]);

  // 把反问标记为已处理（回答或跳过），选项按钮不再可点
  const closeClarify = () => {
    if (!pendingClarifyId) return;
    const id = pendingClarifyId;
    setMessages((current) =>
      current.map((message) =>
        message.id === id && message.clarify
          ? { ...message, clarify: { ...message.clarify, answered: true } }
          : message,
      ),
    );
    setPendingClarifyId(null);
  };

  const startQuery = async (rawQuery = draft) => {
    const query = rawQuery.trim();
    if (!query || isStreaming) return;
    // 有待回答的反问时，这次发送就是对它的回答
    const resume = pendingClarifyId ? query : undefined;
    closeClarify();

    const userMessage: ChatMessage = {
      id: makeId(),
      role: "user",
      content: query,
      createdAt: Date.now(),
    };

    const assistantId = makeId();
    const assistantMessage: ChatMessage = {
      id: assistantId,
      role: "assistant",
      content: "正在连接问数智能体...",
      createdAt: Date.now(),
      status: "streaming",
      steps: [],
    };

    const controller = new AbortController();
    setActiveController(controller);
    setDraft("");
    setMessages((current) => [...current, userMessage, assistantMessage]);

    const onEvent = (event: AgentEvent) => {
      if (event.type === "session") {
        setThreadId(event.thread_id);
        rememberThread(event.thread_id);
        return;
      }
      if (event.type === "clarify") {
        setPendingClarifyId(assistantId);
      }
      // 与恢复历史会话共用同一个事件处理函数，保证实时看到的和恢复出来的一致
      setMessages((current) =>
        current.map((message) =>
          message.id === assistantId ? applyEvent(message, event, query) : message,
        ),
      );
    };

    try {
      await streamQuery(query, { threadId, resume, signal: controller.signal, onEvent });
      setMessages((current) =>
        current.map((message) =>
          message.id === assistantId && message.status === "streaming"
            ? { ...message, status: "done", content: "流程已结束，后端未返回查询结果。" }
            : message,
        ),
      );
    } catch (error) {
      const isAbort = error instanceof DOMException && error.name === "AbortError";
      setMessages((current) =>
        current.map((message) =>
          message.id === assistantId
            ? {
                ...message,
                status: isAbort ? "done" : "error",
                content: isAbort ? "已停止本次查询。" : "无法连接问数接口。",
                error: isAbort ? undefined : error instanceof Error ? error.message : String(error),
              }
            : message,
        ),
      );
    } finally {
      setActiveController(null);
      // 新会话出现在列表里，已有会话的更新时间和次数刷新
      void refreshSessions();
    }
  };

  const stopQuery = () => {
    activeController?.abort();
  };

  const clearConversation = () => {
    if (isStreaming) return;
    setMessages([]);
    setDraft("");
    // 开始新会话：下一次提问不带 thread_id，后端会新建会话，不再承接之前的上文
    setThreadId(null);
    rememberThread(null);
    setPendingClarifyId(null);
  };

  const removeSession = async (id: string) => {
    if (isStreaming) return;
    if (!window.confirm("删除这个会话？删除后无法恢复。")) return;
    try {
      await deleteSession(id);
      if (id === threadId) clearConversation();
    } catch (error) {
      setSessionsError(error instanceof Error ? error.message : String(error));
    }
    void refreshSessions();
  };

  // 改写有误时，把改写后的问题放回输入框，用户修改后作为完整问题重新提问
  const correctRewrite = (standaloneQuestion: string) => {
    if (isStreaming) return;
    setDraft(standaloneQuestion);
  };

  return (
    <div className="h-dvh overflow-hidden bg-parchment text-ink">
      <div className="pointer-events-none fixed inset-0 bg-[linear-gradient(90deg,rgba(32,32,29,0.045)_1px,transparent_1px),linear-gradient(rgba(32,32,29,0.035)_1px,transparent_1px)] bg-[size:48px_48px]" />
      <div className="pointer-events-none fixed inset-0 grain" />

      <div className="relative grid h-full min-h-0 overflow-hidden lg:grid-cols-[300px_minmax(0,1fr)]">
        <aside className="hidden min-h-0 border-r border-ink/10 bg-[#efe6d8]/85 backdrop-blur lg:flex lg:flex-col">
          <div className="border-b border-ink/10 px-5 py-5">
            <div className="flex items-center gap-3">
              <div className="grid h-10 w-10 place-items-center bg-ink text-parchment">
                <BarChart3 className="h-5 w-5" aria-hidden="true" />
              </div>
              <div>
                <div className="text-base font-semibold tracking-[0.02em]">电商问数</div>
                <div className="text-xs text-ink/50">shopkeeper-agent</div>
              </div>
            </div>
          </div>

          <div className="min-h-0 flex-1 space-y-5 overflow-y-auto px-4 py-4">
            <button
              type="button"
              onClick={clearConversation}
              disabled={isStreaming}
              className="flex h-11 w-full items-center justify-center gap-2 bg-ink text-sm font-semibold text-parchment transition hover:bg-soot disabled:cursor-not-allowed disabled:bg-ink/35"
            >
              <MessageSquarePlus className="h-4 w-4" aria-hidden="true" />
              新会话
            </button>

            <section>
              <div className="mb-2 flex items-center gap-2 px-1 text-xs font-semibold uppercase tracking-[0.16em] text-ink/45">
                <MessagesSquare className="h-3.5 w-3.5" aria-hidden="true" />
                历史会话
              </div>
              {sessionsError && (
                <div className="mb-2 px-1 text-xs leading-5 text-tomato/85">{sessionsError}</div>
              )}
              {sessions.length === 0 && !sessionsError && (
                <div className="px-1 text-xs text-ink/45">还没有历史会话，提问后会出现在这里</div>
              )}
              <div className="space-y-1">
                {sessions.map((session) => (
                  <div
                    key={session.thread_id}
                    className={cn(
                      "group flex items-stretch border transition",
                      session.thread_id === threadId
                        ? "border-moss/40 bg-white/80"
                        : "border-transparent hover:border-ink/10 hover:bg-white/50",
                    )}
                  >
                    <button
                      type="button"
                      disabled={isStreaming || loadingSession}
                      onClick={() => openSession(session.thread_id)}
                      className="min-w-0 flex-1 px-3 py-2 text-left disabled:cursor-not-allowed"
                      title={session.title}
                    >
                      <div className="truncate text-sm text-ink/80">{session.title}</div>
                      <div className="mt-0.5 text-[11px] text-ink/45">
                        {formatSessionTime(session.updated_at)} · {session.exchange_count} 次
                      </div>
                    </button>
                    <button
                      type="button"
                      disabled={isStreaming}
                      onClick={() => removeSession(session.thread_id)}
                      className="px-2 text-ink/35 opacity-0 transition hover:text-tomato focus:opacity-100 group-hover:opacity-100 disabled:cursor-not-allowed"
                      title="删除会话"
                      aria-label="删除会话"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                ))}
              </div>
            </section>

            <section>
              <div className="mb-2 flex items-center gap-2 px-1 text-xs font-semibold uppercase tracking-[0.16em] text-ink/45">
                <History className="h-3.5 w-3.5" aria-hidden="true" />
                样例
              </div>
              <div className="space-y-2">
                {examples.map((example) => (
                  <button
                    key={example}
                    type="button"
                    disabled={isStreaming}
                    onClick={() => startQuery(example)}
                    className="w-full border border-ink/10 bg-white/42 px-3 py-3 text-left text-sm leading-5 text-ink/75 transition hover:border-moss/35 hover:bg-white/75 disabled:cursor-not-allowed disabled:opacity-55"
                  >
                    {example}
                  </button>
                ))}
              </div>
            </section>
          </div>

          <div className="border-t border-ink/10 p-4">
            <div className="grid gap-2 text-xs text-ink/55">
              <div className="flex items-center justify-between gap-3">
                <span className="inline-flex items-center gap-2">
                  <Server className="h-3.5 w-3.5" aria-hidden="true" />
                  API
                </span>
                <span className="truncate font-mono">{API_BASE_URL}</span>
              </div>
              <div className="flex items-center justify-between gap-3">
                <span className="inline-flex items-center gap-2">
                  <MessagesSquare className="h-3.5 w-3.5" aria-hidden="true" />
                  会话
                </span>
                <span className="truncate font-mono" title={threadId ?? undefined}>
                  {threadId ? threadId.slice(0, 8) : "未开始"}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-2">
                  <Activity className="h-3.5 w-3.5" aria-hidden="true" />
                  完成
                </span>
                <span>{completedCount}</span>
              </div>
            </div>
          </div>
        </aside>

        <main className="flex min-h-0 min-w-0 flex-col overflow-hidden">
          <header className="flex h-16 shrink-0 items-center justify-between border-b border-ink/10 bg-parchment/88 px-4 backdrop-blur lg:px-6">
            <div className="flex min-w-0 items-center gap-3">
              <div className="grid h-9 w-9 shrink-0 place-items-center bg-moss text-white lg:hidden">
                <BarChart3 className="h-4 w-4" aria-hidden="true" />
              </div>
              <div className="min-w-0">
                <div className="truncate text-sm font-semibold text-ink">智能数据分析 Agent</div>
                <div className="truncate text-xs text-ink/45">FastAPI SSE / LangGraph</div>
              </div>
            </div>
            <button
              type="button"
              onClick={clearConversation}
              disabled={messages.length === 0 || isStreaming}
              className={cn(
                "grid h-9 w-9 place-items-center rounded-full text-ink/55 transition hover:bg-ink/5 hover:text-ink disabled:cursor-not-allowed disabled:opacity-35",
              )}
              title="清空"
              aria-label="清空"
            >
              <Eraser className="h-4 w-4" aria-hidden="true" />
            </button>
          </header>

          <div ref={scrollRef} className="min-h-0 flex-1 overflow-y-auto overscroll-contain">
            {messages.length === 0 ? (
              <EmptyState examples={examples} onUseExample={(example) => setDraft(example)} />
            ) : (
              <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-6 lg:px-8">
                {messages.map((message) => (
                  <MessageBubble
                    key={message.id}
                    message={message}
                    onCorrectRewrite={isStreaming ? undefined : correctRewrite}
                    onPickOption={
                      message.id === pendingClarifyId && !isStreaming ? startQuery : undefined
                    }
                    onSkipClarify={
                      message.id === pendingClarifyId && !isStreaming ? closeClarify : undefined
                    }
                  />
                ))}
              </div>
            )}
          </div>

          <div className="border-t border-ink/10 bg-[#efe6d8]/45 px-4 py-2 text-center text-xs text-ink/45">
            <span className="inline-flex items-center gap-2">
              <Leaf className="h-3.5 w-3.5 text-moss" aria-hidden="true" />
              {isStreaming ? "运行中" : "就绪"}
            </span>
          </div>
          <Composer
            value={draft}
            disabled={!canSubmit}
            isStreaming={isStreaming}
            onChange={setDraft}
            onSubmit={() => startQuery()}
            onStop={stopQuery}
            placeholder={
              pendingClarifyId ? "回答上面的问题，或点“跳过”后直接提新问题..." : undefined
            }
          />
        </main>
      </div>
    </div>
  );
}
