// SSE 流式对话（浏览器原生 EventSource，最稳的 SSE 方案）。
// 打包 URL 参数到 GET 请求，由 EventSource 自动处理流式解析 / 断线重连。

export interface ChatPayload {
  session_id: string
  message: string
  user_id?: string
}

export interface SSEHandlers {
  onThinking?: (text: string) => void
  onToolCall?: (text: string) => void
  onToken?: (text: string) => void
  onRecommend?: (data: unknown) => void
  onEscalate?: (data: unknown) => void
  onDone?: (data: unknown) => void
  onError?: (err: unknown) => void
}

export function streamChat(payload: ChatPayload, handlers: SSEHandlers): () => void {
  const params = new URLSearchParams({
    session_id: payload.session_id,
    message: payload.message,
  })
  if (payload.user_id) params.set('user_id', payload.user_id)

  const url = `/api/chat/stream?${params.toString()}`
  const source = new EventSource(url)

  source.addEventListener('thinking', (e) => handlers.onThinking?.(e.data))
  source.addEventListener('tool_call', (e) => handlers.onToolCall?.(e.data))
  source.addEventListener('token', (e) => handlers.onToken?.(e.data))
  source.addEventListener('recommend', (e) => handlers.onRecommend?.(safeParse(e.data)))
  source.addEventListener('escalate', (e) => handlers.onEscalate?.(safeParse(e.data)))
  source.addEventListener('done', (e) => {
    handlers.onDone?.(safeParse(e.data))
    source.close()
  })
  source.onerror = () => {
    source.close()
    handlers.onError?.(new Error('SSE 连接异常'))
  }

  // 返回 abort 函数，方便上层取消请求
  return () => source.close()
}

function safeParse(s: string): unknown {
  try {
    return JSON.parse(s)
  } catch {
    return s
  }
}
