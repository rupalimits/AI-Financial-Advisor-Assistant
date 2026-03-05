/**
 * AuditLog — paginated table of all RAG interactions for compliance review.
 */

import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { auditApi, type AuditLogItem } from '../api/client'
import { Shield, AlertTriangle, ChevronLeft, ChevronRight, Loader2 } from 'lucide-react'
import { clsx } from 'clsx'

const ACTION_COLORS: Record<string, string> = {
  rag_query:   'bg-blue-900/40 text-blue-300',
  summarize:   'bg-purple-900/40 text-purple-300',
  risk_notes:  'bg-orange-900/40 text-orange-300',
  draft_email: 'bg-teal-900/40 text-teal-300',
}

export function AuditLog() {
  const [page, setPage] = useState(1)
  const [filterAction, setFilterAction] = useState('')
  const PAGE_SIZE = 15

  const { data, isLoading } = useQuery({
    queryKey: ['audit', page, filterAction],
    queryFn: () =>
      auditApi.list({ page, page_size: PAGE_SIZE, action_type: filterAction || undefined })
        .then((r) => r.data),
  })

  const totalPages = data ? Math.ceil(data.total / PAGE_SIZE) : 1

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Shield className="w-5 h-5 text-brand-400" />
          <h3 className="font-semibold text-slate-100">Audit Log</h3>
          {data && <span className="text-xs text-slate-500">{data.total} entries</span>}
        </div>
        <select
          value={filterAction}
          onChange={(e) => { setFilterAction(e.target.value); setPage(1) }}
          className="bg-slate-800 border border-slate-700 rounded-lg px-3 py-1.5 text-sm text-slate-300 focus:outline-none focus:ring-2 focus:ring-brand-500"
        >
          <option value="">All actions</option>
          <option value="rag_query">RAG Query</option>
          <option value="summarize">Summarize</option>
          <option value="risk_notes">Risk Notes</option>
          <option value="draft_email">Draft Email</option>
        </select>
      </div>

      {/* Table */}
      {isLoading ? (
        <div className="flex justify-center py-10"><Loader2 className="w-6 h-6 animate-spin text-slate-500" /></div>
      ) : !data || data.items.length === 0 ? (
        <p className="text-center text-slate-500 py-10 text-sm">No audit entries yet.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-xs text-slate-500 border-b border-slate-800">
                <th className="text-left py-2 pr-4 font-medium">Time</th>
                <th className="text-left py-2 pr-4 font-medium">Action</th>
                <th className="text-left py-2 pr-4 font-medium">Query</th>
                <th className="text-right py-2 pr-4 font-medium">Latency</th>
                <th className="text-right py-2 pr-4 font-medium">Tokens</th>
                <th className="text-center py-2 font-medium">PII</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {data.items.map((log) => (
                <AuditRow key={log.id} log={log} />
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between text-sm text-slate-400">
          <button
            disabled={page <= 1}
            onClick={() => setPage((p) => p - 1)}
            className="flex items-center gap-1 px-3 py-1.5 rounded-lg hover:bg-slate-800 disabled:opacity-30 transition-colors"
          >
            <ChevronLeft className="w-4 h-4" /> Previous
          </button>
          <span className="text-xs text-slate-500">Page {page} of {totalPages}</span>
          <button
            disabled={page >= totalPages}
            onClick={() => setPage((p) => p + 1)}
            className="flex items-center gap-1 px-3 py-1.5 rounded-lg hover:bg-slate-800 disabled:opacity-30 transition-colors"
          >
            Next <ChevronRight className="w-4 h-4" />
          </button>
        </div>
      )}
    </div>
  )
}

function AuditRow({ log }: { log: AuditLogItem }) {
  const [expanded, setExpanded] = useState(false)
  const ts = new Date(log.created_at)

  return (
    <>
      <tr
        className="hover:bg-slate-800/40 cursor-pointer transition-colors"
        onClick={() => setExpanded((p) => !p)}
      >
        <td className="py-2.5 pr-4 text-slate-500 whitespace-nowrap text-xs">
          {ts.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
          <br />
          <span className="text-slate-600">{ts.toLocaleDateString()}</span>
        </td>
        <td className="py-2.5 pr-4">
          <span className={clsx('text-xs font-medium px-2 py-0.5 rounded-full', ACTION_COLORS[log.action_type] ?? 'bg-slate-800 text-slate-400')}>
            {log.action_type.replace('_', ' ')}
          </span>
        </td>
        <td className="py-2.5 pr-4 text-slate-300 max-w-xs truncate">{log.query}</td>
        <td className="py-2.5 pr-4 text-right text-slate-400 text-xs">{log.latency_ms}ms</td>
        <td className="py-2.5 pr-4 text-right text-slate-400 text-xs">{log.total_tokens}</td>
        <td className="py-2.5 text-center">
          {log.pii_detected && <AlertTriangle className="w-4 h-4 text-yellow-400 mx-auto" />}
        </td>
      </tr>
      {expanded && (
        <tr>
          <td colSpan={6} className="pb-3 px-2">
            <div className="bg-slate-900 border border-slate-700 rounded-lg p-3 text-xs space-y-1.5">
              <div><span className="text-slate-500">Session:</span> <span className="text-slate-400 font-mono">{log.session_id}</span></div>
              <div><span className="text-slate-500">Model:</span> <span className="text-slate-400">{log.model_used}</span></div>
              <div><span className="text-slate-500">Prompt version:</span> <span className="text-slate-400">{log.prompt_version}</span></div>
              <div className="pt-1"><span className="text-slate-500">Full query:</span>
                <p className="text-slate-300 mt-0.5">{log.query}</p>
              </div>
            </div>
          </td>
        </tr>
      )}
    </>
  )
}

