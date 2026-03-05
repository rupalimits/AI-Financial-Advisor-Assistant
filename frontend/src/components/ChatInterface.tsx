/**
 * ChatInterface — SSE-streaming chat with source citation cards.
 */

import { useState, useRef, useEffect, KeyboardEvent } from 'react'
import { useMutation } from '@tanstack/react-query'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { chatApi, type ChatResponse, type SourceCitation } from '../api/client'
import { useChatStore } from '../store/chatStore'
import { Send, Bot, User, AlertTriangle, ChevronDown, ChevronUp, Loader2 } from 'lucide-react'
import { clsx } from 'clsx'

let msgCounter = 0
const newId = () => `msg-${++msgCounter}`

export function ChatInterface() {
  const [input, setInput] = useState('')
  const [expandedCitations, setExpandedCitations] = useState<Record<string, boolean>>({})
  const bottomRef = useRef<HTMLDivElement>(null)

  const { messages, isStreaming, selectedDocIds, clientNameFilter, sessionId,
    addMessage, setStreaming, setSessionId } = useChatStore()

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const mutation = useMutation({
    mutationFn: (query: string) =>
      chatApi.query({ query, session_id: sessionId ?? undefined, document_ids: selectedDocIds, client_name: clientNameFilter || undefined }),
    onMutate: (query) => {
      setStreaming(true)
      addMessage({ id: newId(), role: 'user', content: query, timestamp: new Date().toISOString() })
      addMessage({ id: newId(), role: 'assistant', content: '', timestamp: new Date().toISOString() })
    },
    onSuccess: (res) => {
      const data = res.data as ChatResponse
      if (data.session_id) setSessionId(data.session_id)

      // Replace the placeholder assistant message with the real response
      useChatStore.setState((s) => {
        const msgs = [...s.messages]
        const last = msgs[msgs.length - 1]
        msgs[msgs.length - 1] = {
          ...last,
          content: data.response,
          citations: data.source_citations,
          pii_detected: data.pii_detected,
          latency_ms: data.latency_ms,
          token_usage: data.token_usage,
        }
        return { messages: msgs }
      })
      setStreaming(false)
    },
    onError: () => {
      useChatStore.setState((s) => {
        const msgs = [...s.messages]
        msgs[msgs.length - 1] = { ...msgs[msgs.length - 1], content: '⚠️ An error occurred. Please try again.' }
        return { messages: msgs }
      })
      setStreaming(false)
    },
  })

  const sendMessage = () => {
    const query = input.trim()
    if (!query || isStreaming) return
    setInput('')
    mutation.mutate(query)
  }

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage() }
  }

  const toggleCitations = (id: string) =>
    setExpandedCitations((prev) => ({ ...prev, [id]: !prev[id] }))

  return (
    <div className="flex flex-col h-full">
      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-4 py-4 space-y-4">
        {messages.length === 0 && (
          <div className="flex flex-col items-center justify-center h-full text-center text-slate-500 gap-3">
            <Bot className="w-12 h-12 opacity-30" />
            <p className="text-lg font-medium">AI Financial Advisor Assistant</p>
            <p className="text-sm">Upload documents, then ask questions about portfolios, risks, or markets.</p>
            <div className="flex flex-wrap gap-2 mt-4 justify-center">
              {[
                'Summarize the portfolio performance',
                'What are the key risk factors?',
                "What was last quarter's revenue?",
                'Draft a client update email',
              ].map((hint) => (
                <button
                  key={hint}
                  onClick={() => { setInput(hint); }}
                  className="text-xs bg-slate-800 border border-slate-700 rounded-full px-3 py-1.5 hover:border-brand-500 hover:text-brand-400 transition-colors"
                >
                  {hint}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg) => (
          <div key={msg.id} className={clsx('flex gap-3', msg.role === 'user' ? 'justify-end' : 'justify-start')}>
            {msg.role === 'assistant' && (
              <div className="w-8 h-8 rounded-full bg-brand-700 flex items-center justify-center shrink-0 mt-1">
                <Bot className="w-4 h-4" />
              </div>
            )}
            <div className={clsx('max-w-[75%] space-y-2', msg.role === 'user' ? 'items-end' : 'items-start')}>
              <div className={clsx(
                'rounded-2xl px-4 py-3 text-sm',
                msg.role === 'user'
                  ? 'bg-brand-600 text-white rounded-br-sm'
                  : 'bg-slate-800 border border-slate-700 text-slate-100 rounded-bl-sm'
              )}>
                {msg.role === 'assistant' && !msg.content ? (
                  <Loader2 className="w-4 h-4 animate-spin text-slate-400" />
                ) : (
                  <div className="prose prose-invert prose-sm max-w-none">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>{msg.content}</ReactMarkdown>
                  </div>
                )}
              </div>

              {/* PII warning */}
              {msg.pii_detected && (
                <div className="flex items-center gap-1 text-xs text-yellow-400">
                  <AlertTriangle className="w-3 h-3" /> PII detected and redacted
                </div>
              )}

              {/* Citations */}
              {msg.citations && msg.citations.length > 0 && (
                <div className="text-xs">
                  <button
                    onClick={() => toggleCitations(msg.id)}
                    className="flex items-center gap-1 text-slate-400 hover:text-slate-200 transition-colors"
                  >
                    {expandedCitations[msg.id] ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
                    {msg.citations.length} source{msg.citations.length > 1 ? 's' : ''}
                  </button>
                  {expandedCitations[msg.id] && (
                    <div className="mt-1.5 space-y-1">
                      {msg.citations.map((c, i) => (
                        <CitationCard key={c.chunk_id} citation={c} index={i + 1} />
                      ))}
                    </div>
                  )}
                </div>
              )}

              {/* Metrics */}
              {msg.latency_ms && (
                <p className="text-xs text-slate-600">
                  {msg.latency_ms}ms · {msg.token_usage?.total_tokens ?? 0} tokens
                </p>
              )}
            </div>
            {msg.role === 'user' && (
              <div className="w-8 h-8 rounded-full bg-slate-700 flex items-center justify-center shrink-0 mt-1">
                <User className="w-4 h-4" />
              </div>
            )}
          </div>
        ))}
        <div ref={bottomRef} />
      </div>

      {/* Input bar */}
      <div className="border-t border-slate-800 p-4">
        <div className="flex gap-2 items-end bg-slate-800 border border-slate-700 rounded-xl p-2">
          <textarea
            rows={2}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask about portfolios, risks, financials… (Enter to send)"
            className="flex-1 bg-transparent text-sm text-slate-100 placeholder-slate-500 resize-none focus:outline-none px-2 py-1"
          />
          <button
            onClick={sendMessage}
            disabled={!input.trim() || isStreaming}
            className="p-2.5 bg-brand-600 hover:bg-brand-700 disabled:opacity-40 rounded-lg text-white transition-colors shrink-0"
          >
            {isStreaming ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
          </button>
        </div>
        {selectedDocIds.length > 0 && (
          <p className="text-xs text-slate-500 mt-1.5 pl-2">
            🔍 Searching in {selectedDocIds.length} selected document{selectedDocIds.length > 1 ? 's' : ''}
          </p>
        )}
      </div>
    </div>
  )
}

function CitationCard({ citation, index }: { citation: SourceCitation; index: number }) {
  return (
    <div className="bg-slate-900 border border-slate-700 rounded-md px-2.5 py-1.5 text-slate-400">
      <span className="text-slate-300 font-medium">[{index}]</span>
      {citation.section_title && <span className="ml-1">{citation.section_title}</span>}
      {citation.page_number && <span className="ml-1 text-slate-500">· p.{citation.page_number}</span>}
      {citation.rerank_score != null && (
        <span className="ml-1 text-slate-600">· score: {citation.rerank_score.toFixed(3)}</span>
      )}
    </div>
  )
}

