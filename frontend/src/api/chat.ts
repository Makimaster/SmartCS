// SSE 流式对话（模块 6 对接模块 5 的 /api/chat/stream）。
// 注意：原生 EventSource 只支持 GET，这里用 fetch + ReadableStream 解析 SSE。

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

export async function streamChat(payload: ChatPayload, handlers: SSEHandlers) {
  let retries = 0
  const maxRetries = 3
  const baseDelay = 1000

  async function attempt() {
    try {
      const resp = await fetch('/api/chat/stream', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      })
      if (!resp.body) throw new Error('无响应流')

      const reader = resp.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''

      // eslint-disable-next-line no-constant-condition
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })

        const parts = buffer.split('\n\n')
        buffer = parts.pop() ?? ''
        for (const part of parts) {
          let event = 'message'
          let data = ''
          for (const line of part.split('\n')) {
            if (line.startsWith('event:')) event = line.slice(6).trim()
            else if (line.startsWith('data:')) data += line.slice(5).trim()
          }
          dispatch(event, data, handlers)
        }
      }
    } catch (err) {
      if (retries < maxRetries) {
        retries++
        const delay = baseDelay * Math.pow(2, retries - 1)
        handlers.onError?.(`重连中 (${retries}/${maxRetries})...`)
        await new Promise((r) => setTimeout(r, delay))
        return attempt()
      }
      handlers.onError?.(err)
    }
  }

  await attempt()
}

function dispatch(event: string, data: string, h: SSEHandlers) {
  switch (event) {
    case 'thinking':
      h.onThinking?.(data)
      break
    case 'tool_call':
      h.onToolCall?.(data)
      break
    case 'token':
      h.onToken?.(data)
      break
    case 'recommend':
      h.onRecommend?.(safeParse(data))
      break
    case 'escalate':
      h.onEscalate?.(safeParse(data))
      break
    case 'done':
      h.onDone?.(safeParse(data))
      break
  }
}

function safeParse(s: string): unknown {
  try {
    return JSON.parse(s)
  } catch {
    return s
  }
}
