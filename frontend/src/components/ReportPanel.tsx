/**
 * ReportPanel — generate portfolio summaries, risk notes, and draft client emails.
 */

import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { reportsApi, documentsApi, type ReportResponse } from '../api/client'
import { FileBarChart, ShieldAlert, Mail, ChevronDown, ChevronUp, Loader2, Copy, Check } from 'lucide-react'
import { clsx } from 'clsx'

type ReportType = 'summary' | 'risk' | 'email'

export function ReportPanel() {
  const [activeReport, setActiveReport] = useState<ReportType>('summary')
  const [selectedDocs, setSelectedDocs] = useState<string[]>([])
  const [clientName, setClientName] = useState('')
  const [emailPurpose, setEmailPurpose] = useState('Quarterly portfolio review')
  const [result, setResult] = useState<ReportResponse | null>(null)
  const [copied, setCopied] = useState(false)
  const [expandedSections, setExpandedSections] = useState<Record<string, boolean>>({})

  const { data: documents = [] } = useQuery({
    queryKey: ['documents'],
    queryFn: () => documentsApi.list({ status: 'indexed' }).then((r) => r.data),
  })

  const mutation = useMutation({
    mutationFn: () => {
      const docs = selectedDocs.length > 0 ? selectedDocs : documents.map((d) => d.id)
      if (activeReport === 'summary') return reportsApi.summarize(docs, clientName || undefined)
      if (activeReport === 'risk') return reportsApi.riskNotes(docs, clientName || undefined)
      return reportsApi.draftEmail(docs, emailPurpose, clientName || undefined)
    },
    onSuccess: (res) => setResult(res.data),
  })

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text).then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    })
  }

  const toggleSection = (key: string) =>
    setExpandedSections((p) => ({ ...p, [key]: !p[key] }))

  const tabs: { id: ReportType; label: string; icon: React.ReactNode }[] = [
    { id: 'summary', label: 'Portfolio Summary', icon: <FileBarChart className="w-4 h-4" /> },
    { id: 'risk',    label: 'Risk Notes',         icon: <ShieldAlert className="w-4 h-4" /> },
    { id: 'email',   label: 'Draft Email',         icon: <Mail className="w-4 h-4" /> },
  ]

  return (
    <div className="space-y-5">
      {/* Tabs */}
      <div className="flex gap-1 bg-slate-900 p-1 rounded-lg">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            onClick={() => { setActiveReport(tab.id); setResult(null) }}
            className={clsx(
              'flex-1 flex items-center justify-center gap-1.5 text-sm py-2 rounded-md transition-colors',
              activeReport === tab.id
                ? 'bg-brand-600 text-white'
                : 'text-slate-400 hover:text-slate-200'
            )}
          >
            {tab.icon}{tab.label}
          </button>
        ))}
      </div>

      {/* Controls */}
      <div className="space-y-3">
        <input
          type="text"
          placeholder="Client name (optional)"
          value={clientName}
          onChange={(e) => setClientName(e.target.value)}
          className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-brand-500"
        />

        {activeReport === 'email' && (
          <input
            type="text"
            placeholder="Email purpose / context"
            value={emailPurpose}
            onChange={(e) => setEmailPurpose(e.target.value)}
            className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-brand-500"
          />
        )}

        {/* Document selector */}
        <div>
          <p className="text-xs text-slate-500 mb-1.5">Documents to include ({selectedDocs.length === 0 ? 'all indexed' : `${selectedDocs.length} selected`})</p>
          <div className="max-h-36 overflow-y-auto space-y-1">
            {documents.map((doc) => (
              <label key={doc.id} className="flex items-center gap-2 cursor-pointer group">
                <input
                  type="checkbox"
                  checked={selectedDocs.includes(doc.id)}
                  onChange={(e) =>
                    setSelectedDocs((prev) =>
                      e.target.checked ? [...prev, doc.id] : prev.filter((id) => id !== doc.id)
                    )
                  }
                  className="accent-brand-500"
                />
                <span className="text-xs text-slate-400 group-hover:text-slate-200 truncate">
                  {doc.original_filename}
                  {doc.client_name && ` (${doc.client_name})`}
                </span>
              </label>
            ))}
          </div>
        </div>

        <button
          onClick={() => mutation.mutate()}
          disabled={mutation.isPending || documents.length === 0}
          className="w-full py-2.5 bg-brand-600 hover:bg-brand-700 disabled:opacity-40 rounded-lg text-sm font-medium text-white transition-colors flex items-center justify-center gap-2"
        >
          {mutation.isPending ? (
            <><Loader2 className="w-4 h-4 animate-spin" /> Generating…</>
          ) : (
            <>Generate {tabs.find((t) => t.id === activeReport)?.label}</>
          )}
        </button>
      </div>

      {/* Result */}
      {result && (
        <div className="bg-slate-900 border border-slate-700 rounded-xl overflow-hidden">
          <div className="flex items-center justify-between px-4 py-3 border-b border-slate-700">
            <p className="text-sm font-medium text-slate-200">Generated Output</p>
            <div className="flex items-center gap-3 text-xs text-slate-500">
              <span>{result.latency_ms}ms</span>
              <button
                onClick={() => copyToClipboard(JSON.stringify(result.data, null, 2))}
                className="flex items-center gap-1 hover:text-slate-200 transition-colors"
              >
                {copied ? <Check className="w-3.5 h-3.5 text-green-400" /> : <Copy className="w-3.5 h-3.5" />}
                {copied ? 'Copied' : 'Copy'}
              </button>
            </div>
          </div>
          <div className="p-4">
            <ReportOutput data={result.data} reportType={activeReport} expandedSections={expandedSections} toggleSection={toggleSection} />
          </div>
        </div>
      )}
    </div>
  )
}

function ReportOutput({
  data, reportType, expandedSections, toggleSection
}: {
  data: Record<string, unknown>
  reportType: ReportType
  expandedSections: Record<string, boolean>
  toggleSection: (key: string) => void
}) {
  if (reportType === 'email' && data.subject && data.body) {
    return (
      <div className="space-y-3">
        <div>
          <p className="text-xs text-slate-500 mb-1">Subject</p>
          <p className="text-sm font-medium text-slate-100">{data.subject as string}</p>
        </div>
        <div>
          <p className="text-xs text-slate-500 mb-1">Body</p>
          <pre className="text-sm text-slate-300 whitespace-pre-wrap font-sans leading-relaxed">{data.body as string}</pre>
        </div>
      </div>
    )
  }

  if (reportType === 'risk' && data.risk_level) {
    const level = data.risk_level as string
    const levelColor = { Low: 'text-green-400', Medium: 'text-yellow-400', High: 'text-orange-400', Critical: 'text-red-400' }[level] ?? 'text-slate-300'
    const risks = (data.identified_risks as Array<Record<string, string>>) ?? []
    return (
      <div className="space-y-3">
        <div className="flex items-center gap-2">
          <span className={clsx('text-lg font-bold', levelColor)}>{level} Risk</span>
          <span className="text-sm text-slate-400">{data.risk_summary as string}</span>
        </div>
        {risks.map((risk, i) => (
          <div key={i} className="bg-slate-800 rounded-lg p-3 text-sm space-y-1">
            <div className="flex items-center justify-between">
              <span className="font-medium text-slate-200">{risk.category}</span>
              <span className={clsx('text-xs font-medium',
                risk.severity === 'High' ? 'text-red-400' : risk.severity === 'Medium' ? 'text-yellow-400' : 'text-green-400'
              )}>{risk.severity}</span>
            </div>
            <p className="text-slate-400">{risk.description}</p>
            {risk.evidence && <p className="text-xs text-slate-500 italic">"{risk.evidence}"</p>}
          </div>
        ))}
      </div>
    )
  }

  // Default: summary / raw JSON
  return (
    <div className="space-y-2">
      {Object.entries(data).map(([key, value]) => (
        <div key={key}>
          <button
            onClick={() => toggleSection(key)}
            className="flex items-center gap-1 text-xs text-slate-400 hover:text-slate-200 capitalize mb-1"
          >
            {expandedSections[key] ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
            {key.replace(/_/g, ' ')}
          </button>
          {expandedSections[key] && (
            <pre className="text-xs text-slate-300 bg-slate-800 rounded-md p-2 overflow-x-auto">
              {JSON.stringify(value, null, 2)}
            </pre>
          )}
        </div>
      ))}
    </div>
  )
}

