import { useState, useEffect } from 'react'
import { useAuthStore, useChatStore } from './store/chatStore'
import { authApi } from './api/client'
import { ChatInterface } from './components/ChatInterface'
import { DocumentUpload } from './components/DocumentUpload'
import { ReportPanel } from './components/ReportPanel'
import { AuditLog } from './components/AuditLog'
import {
  MessageSquare, Upload, BarChart3, Shield, LogOut,
  TrendingUp, Menu, X, ChevronRight
} from 'lucide-react'
import { clsx } from 'clsx'

type Tab = 'chat' | 'documents' | 'reports' | 'audit'

function LoginPage() {
  const [email, setEmail] = useState('advisor@ragfinance.com')
  const [password, setPassword] = useState('Advisor123!')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const { setToken, setUser } = useAuthStore()

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError('')
    try {
      const res = await authApi.login(email, password)
      setToken(res.data.access_token)
      const meRes = await authApi.me()
      setUser(meRes.data)
    } catch {
      setError('Invalid credentials. Try: advisor@ragfinance.com / Advisor123!')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-slate-950 flex items-center justify-center p-4">
      <div className="w-full max-w-sm">
        <div className="text-center mb-8">
          <div className="w-14 h-14 bg-brand-600 rounded-2xl flex items-center justify-center mx-auto mb-4">
            <TrendingUp className="w-7 h-7 text-white" />
          </div>
          <h1 className="text-2xl font-bold text-slate-100">AI Financial Advisor</h1>
          <p className="text-slate-500 text-sm mt-1">Secure RAG-powered assistant</p>
        </div>
        <form onSubmit={handleLogin} className="space-y-4">
          <input
            type="email" value={email} onChange={(e) => setEmail(e.target.value)}
            placeholder="Email" required
            className="w-full bg-slate-800 border border-slate-700 rounded-xl px-4 py-3 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-brand-500"
          />
          <input
            type="password" value={password} onChange={(e) => setPassword(e.target.value)}
            placeholder="Password" required
            className="w-full bg-slate-800 border border-slate-700 rounded-xl px-4 py-3 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-brand-500"
          />
          {error && <p className="text-red-400 text-xs bg-red-900/20 border border-red-800 rounded-lg px-3 py-2">{error}</p>}
          <button
            type="submit" disabled={loading}
            className="w-full py-3 bg-brand-600 hover:bg-brand-700 disabled:opacity-50 rounded-xl text-sm font-medium text-white transition-colors"
          >
            {loading ? 'Signing in…' : 'Sign In'}
          </button>
        </form>
        <p className="text-center text-xs text-slate-600 mt-6">Demo: advisor@ragfinance.com / Advisor123!</p>
      </div>
    </div>
  )
}

function MainApp() {
  const [activeTab, setActiveTab] = useState<Tab>('chat')
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const { user, logout } = useAuthStore()
  const clearChat = useChatStore((s) => s.clearChat)

  const navItems: { id: Tab; label: string; icon: React.ReactNode }[] = [
    { id: 'chat',      label: 'Chat',      icon: <MessageSquare className="w-5 h-5" /> },
    { id: 'documents', label: 'Documents', icon: <Upload className="w-5 h-5" /> },
    { id: 'reports',   label: 'Reports',   icon: <BarChart3 className="w-5 h-5" /> },
    { id: 'audit',     label: 'Audit Log', icon: <Shield className="w-5 h-5" /> },
  ]

  const TITLES: Record<Tab, string> = {
    chat:      'AI Assistant',
    documents: 'Document Library',
    reports:   'Report Generator',
    audit:     'Audit & Compliance',
  }

  return (
    <div className="flex h-screen bg-slate-950 overflow-hidden">
      {/* Sidebar */}
      <aside className={clsx(
        'flex flex-col bg-slate-900 border-r border-slate-800 transition-all duration-300 shrink-0',
        sidebarOpen ? 'w-56' : 'w-16'
      )}>
        {/* Logo */}
        <div className="flex items-center gap-3 px-4 py-5 border-b border-slate-800">
          <div className="w-8 h-8 bg-brand-600 rounded-lg flex items-center justify-center shrink-0">
            <TrendingUp className="w-4 h-4 text-white" />
          </div>
          {sidebarOpen && <span className="font-bold text-slate-100 text-sm">RAGFinance</span>}
        </div>

        {/* Nav */}
        <nav className="flex-1 py-4 space-y-1 px-2">
          {navItems.map((item) => (
            <button
              key={item.id}
              onClick={() => setActiveTab(item.id)}
              className={clsx(
                'w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition-colors',
                activeTab === item.id
                  ? 'bg-brand-600/20 text-brand-400 font-medium'
                  : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800'
              )}
            >
              {item.icon}
              {sidebarOpen && <span>{item.label}</span>}
              {sidebarOpen && activeTab === item.id && <ChevronRight className="w-3.5 h-3.5 ml-auto" />}
            </button>
          ))}
        </nav>

        {/* User + collapse */}
        <div className="border-t border-slate-800 p-3 space-y-2">
          {sidebarOpen && user && (
            <div className="px-2 py-1">
              <p className="text-xs font-medium text-slate-300 truncate">{user.full_name}</p>
              <p className="text-xs text-slate-500">{user.role}</p>
            </div>
          )}
          <div className="flex gap-1">
            <button
              onClick={() => { logout(); clearChat() }}
              className={clsx(
                'flex items-center gap-2 px-3 py-2 rounded-lg text-slate-400 hover:text-red-400 hover:bg-slate-800 transition-colors text-sm',
                sidebarOpen ? 'flex-1' : 'w-full justify-center'
              )}
              title="Sign out"
            >
              <LogOut className="w-4 h-4 shrink-0" />
              {sidebarOpen && 'Sign out'}
            </button>
            <button
              onClick={() => setSidebarOpen((p) => !p)}
              className="p-2 rounded-lg text-slate-400 hover:text-slate-200 hover:bg-slate-800 transition-colors"
              title="Toggle sidebar"
            >
              {sidebarOpen ? <X className="w-4 h-4" /> : <Menu className="w-4 h-4" />}
            </button>
          </div>
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 flex flex-col min-w-0 overflow-hidden">
        {/* Topbar */}
        <header className="flex items-center justify-between px-6 py-4 border-b border-slate-800 shrink-0">
          <h2 className="font-semibold text-slate-100">{TITLES[activeTab]}</h2>
          {activeTab === 'chat' && (
            <button
              onClick={clearChat}
              className="text-xs text-slate-500 hover:text-slate-300 px-3 py-1.5 rounded-lg hover:bg-slate-800 transition-colors"
            >
              New conversation
            </button>
          )}
        </header>

        {/* Page content */}
        <div className={clsx('flex-1 overflow-hidden', activeTab === 'chat' ? 'flex flex-col' : 'overflow-y-auto p-6')}>
          {activeTab === 'chat' && <ChatInterface />}
          {activeTab === 'documents' && <DocumentUpload />}
          {activeTab === 'reports' && <ReportPanel />}
          {activeTab === 'audit' && <AuditLog />}
        </div>
      </main>
    </div>
  )
}

export default function App() {
  const { token, setUser } = useAuthStore()

  // Validate stored token on mount
  useEffect(() => {
    if (token) {
      authApi.me().then((r) => setUser(r.data)).catch(() => useAuthStore.getState().logout())
    }
  }, [token, setUser])

  return token ? <MainApp /> : <LoginPage />
}

