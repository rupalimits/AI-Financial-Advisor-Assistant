/**
 * DocumentUpload — drag-and-drop PDF uploader with real-time status polling.
 */

import { useCallback, useState } from 'react'
import { useDropzone } from 'react-dropzone'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { documentsApi, type DocumentResponse } from '../api/client'
import { Upload, FileText, Trash2, RefreshCw, CheckCircle, Clock, AlertCircle, Loader2 } from 'lucide-react'
import { clsx } from 'clsx'

const STATUS_ICONS: Record<string, React.ReactNode> = {
  pending:    <Clock className="w-4 h-4 text-yellow-400" />,
  processing: <Loader2 className="w-4 h-4 text-blue-400 animate-spin" />,
  indexed:    <CheckCircle className="w-4 h-4 text-green-400" />,
  failed:     <AlertCircle className="w-4 h-4 text-red-400" />,
}

const STATUS_LABEL: Record<string, string> = {
  pending:    'Pending',
  processing: 'Processing…',
  indexed:    'Indexed',
  failed:     'Failed',
}

export function DocumentUpload() {
  const qc = useQueryClient()
  const [clientName, setClientName] = useState('')
  const [ticker, setTicker] = useState('')
  const [docType, setDocType] = useState('other')

  const { data: documents = [], isLoading } = useQuery({
    queryKey: ['documents'],
    queryFn: () => documentsApi.list().then((r) => r.data),
    refetchInterval: (data) =>
      (data as DocumentResponse[] | undefined)?.some((d) => d.status === 'processing' || d.status === 'pending')
        ? 3000
        : false,
  })

  const uploadMutation = useMutation({
    mutationFn: (file: File) =>
      documentsApi.upload(file, { document_type: docType, client_name: clientName || undefined, ticker: ticker || undefined }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['documents'] }),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => documentsApi.delete(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['documents'] }),
  })

  const reIngestMutation = useMutation({
    mutationFn: (id: string) => documentsApi.reIngest(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['documents'] }),
  })

  const onDrop = useCallback(
    (accepted: File[]) => {
      accepted.forEach((file) => uploadMutation.mutate(file))
    },
    [uploadMutation]
  )

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'application/pdf': ['.pdf'],
      'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx'],
      'text/plain': ['.txt'],
    },
    maxSize: 50 * 1024 * 1024,
  })

  return (
    <div className="space-y-6">
      {/* Upload metadata */}
      <div className="grid grid-cols-3 gap-3">
        <input
          type="text"
          placeholder="Client name (optional)"
          value={clientName}
          onChange={(e) => setClientName(e.target.value)}
          className="col-span-1 bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-brand-500"
        />
        <input
          type="text"
          placeholder="Ticker (e.g. AAPL)"
          value={ticker}
          onChange={(e) => setTicker(e.target.value.toUpperCase())}
          className="bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-brand-500"
        />
        <select
          value={docType}
          onChange={(e) => setDocType(e.target.value)}
          className="bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100 focus:outline-none focus:ring-2 focus:ring-brand-500"
        >
          <option value="other">Other</option>
          <option value="sec_10k">SEC 10-K</option>
          <option value="sec_10q">SEC 10-Q</option>
          <option value="sec_8k">SEC 8-K</option>
          <option value="portfolio">Portfolio</option>
          <option value="fomc_minutes">FOMC Minutes</option>
        </select>
      </div>

      {/* Dropzone */}
      <div
        {...getRootProps()}
        className={clsx(
          'border-2 border-dashed rounded-xl p-10 text-center cursor-pointer transition-colors',
          isDragActive
            ? 'border-brand-500 bg-brand-900/20'
            : 'border-slate-700 hover:border-slate-500 bg-slate-900/40'
        )}
      >
        <input {...getInputProps()} />
        <Upload className="w-10 h-10 mx-auto mb-3 text-slate-500" />
        {isDragActive ? (
          <p className="text-brand-400 font-medium">Drop files here…</p>
        ) : (
          <>
            <p className="text-slate-300 font-medium">Drag & drop financial documents</p>
            <p className="text-slate-500 text-sm mt-1">PDF, DOCX, TXT · Max 50 MB</p>
          </>
        )}
        {uploadMutation.isPending && (
          <div className="mt-3 flex items-center justify-center gap-2 text-blue-400 text-sm">
            <Loader2 className="w-4 h-4 animate-spin" /> Uploading…
          </div>
        )}
      </div>

      {/* Document list */}
      {isLoading ? (
        <div className="flex justify-center py-8"><Loader2 className="w-6 h-6 animate-spin text-slate-500" /></div>
      ) : documents.length === 0 ? (
        <p className="text-center text-slate-500 text-sm py-4">No documents yet. Upload your first file above.</p>
      ) : (
        <div className="space-y-2">
          {documents.map((doc) => (
            <div
              key={doc.id}
              className="flex items-center gap-3 bg-slate-800/60 border border-slate-700 rounded-lg px-4 py-3"
            >
              <FileText className="w-5 h-5 text-slate-400 shrink-0" />
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-slate-200 truncate">{doc.original_filename}</p>
                <p className="text-xs text-slate-500">
                  {doc.client_name && <span className="mr-2">👤 {doc.client_name}</span>}
                  {doc.ticker && <span className="mr-2">📈 {doc.ticker}</span>}
                  {doc.total_chunks > 0 && <span>{doc.total_chunks} chunks</span>}
                </p>
              </div>
              <div className="flex items-center gap-1 text-xs">
                {STATUS_ICONS[doc.status]}
                <span className={clsx('ml-1',
                  doc.status === 'indexed' ? 'text-green-400' :
                  doc.status === 'failed'  ? 'text-red-400' :
                  doc.status === 'processing' ? 'text-blue-400' : 'text-yellow-400'
                )}>
                  {STATUS_LABEL[doc.status]}
                </span>
              </div>
              <div className="flex gap-1">
                {doc.status === 'failed' && (
                  <button
                    onClick={() => reIngestMutation.mutate(doc.id)}
                    className="p-1.5 rounded-md hover:bg-slate-700 text-slate-400 hover:text-blue-400 transition-colors"
                    title="Retry ingestion"
                  >
                    <RefreshCw className="w-4 h-4" />
                  </button>
                )}
                <button
                  onClick={() => deleteMutation.mutate(doc.id)}
                  className="p-1.5 rounded-md hover:bg-slate-700 text-slate-400 hover:text-red-400 transition-colors"
                  title="Delete document"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

