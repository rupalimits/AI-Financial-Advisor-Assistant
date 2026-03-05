/**
 * Global Zustand store — auth state + chat session management.
 */

import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { SourceCitation, UserResponse } from '../api/client'

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  citations?: SourceCitation[]
  pii_detected?: boolean
  latency_ms?: number
  token_usage?: Record<string, number>
  timestamp: string
}

interface AuthState {
  token: string | null
  user: UserResponse | null
  setToken: (token: string) => void
  setUser: (user: UserResponse) => void
  logout: () => void
}

interface ChatState {
  sessionId: string | null
  messages: ChatMessage[]
  isStreaming: boolean
  selectedDocIds: string[]
  clientNameFilter: string
  setSessionId: (id: string) => void
  addMessage: (msg: ChatMessage) => void
  updateLastMessage: (content: string) => void
  setStreaming: (v: boolean) => void
  setSelectedDocs: (ids: string[]) => void
  setClientNameFilter: (name: string) => void
  clearChat: () => void
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      token: null,
      user: null,
      setToken: (token) => {
        localStorage.setItem('access_token', token)
        set({ token })
      },
      setUser: (user) => set({ user }),
      logout: () => {
        localStorage.removeItem('access_token')
        set({ token: null, user: null })
      },
    }),
    { name: 'auth-store', partialize: (s) => ({ token: s.token, user: s.user }) }
  )
)

export const useChatStore = create<ChatState>()((set) => ({
  sessionId: null,
  messages: [],
  isStreaming: false,
  selectedDocIds: [],
  clientNameFilter: '',
  setSessionId: (id) => set({ sessionId: id }),
  addMessage: (msg) => set((s) => ({ messages: [...s.messages, msg] })),
  updateLastMessage: (content) =>
    set((s) => {
      const msgs = [...s.messages]
      if (msgs.length > 0) msgs[msgs.length - 1] = { ...msgs[msgs.length - 1], content }
      return { messages: msgs }
    }),
  setStreaming: (v) => set({ isStreaming: v }),
  setSelectedDocs: (ids) => set({ selectedDocIds: ids }),
  setClientNameFilter: (name) => set({ clientNameFilter: name }),
  clearChat: () => set({ messages: [], sessionId: null }),
}))

