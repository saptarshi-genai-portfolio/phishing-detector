import { useEffect, useRef, useState } from 'react'
import type { ChangeEvent, FormEvent } from 'react'
import {
  fetchJobStatus,
  uploadEmailForAnalysis,
} from './api/phishingApi'
import type { AnalysisResult, EngineResult, Verdict } from './api/phishingApi'

type UiStatus = 'idle' | 'uploading' | 'polling' | 'completed' | 'failed'

const POLL_INTERVAL_MS = 1500

const VERDICT_STYLES: Record<
  Verdict,
  {
    banner: string
    badge: string
    bar: string
    label: string
    description: string
  }
> = {
  PHISHING: {
    banner: 'border-red-200 bg-red-50 text-red-950',
    badge: 'bg-red-600 text-white',
    bar: 'bg-red-600',
    label: 'PHISHING',
    description:
      'High-confidence phishing indicators detected. Do not click links or enter credentials.',
  },
  SUSPICIOUS: {
    banner: 'border-amber-200 bg-amber-50 text-amber-950',
    badge: 'bg-amber-500 text-white',
    bar: 'bg-amber-500',
    label: 'SUSPICIOUS',
    description:
      'Multiple suspicious signals detected across engines. Verify sender authenticity before acting.',
  },
  LIKELY_SAFE: {
    banner: 'border-emerald-200 bg-emerald-50 text-emerald-950',
    badge: 'bg-emerald-600 text-white',
    bar: 'bg-emerald-600',
    label: 'LIKELY SAFE',
    description:
      'No strong phishing or visual impersonation indicators were detected.',
  },
}

function formatPercent(value: number): string {
  return `${Math.round(Math.max(0, Math.min(1, value)) * 100)}%`
}

function scoreBarColor(score: number): string {
  if (score > 0.8) return 'bg-red-600'
  if (score > 0.5) return 'bg-amber-500'
  return 'bg-emerald-600'
}

interface EngineCardProps {
  title: string
  subtitle: string
  engine: EngineResult
  extraLabel?: string
  extraItems?: string[]
}

function EngineCard({
  title,
  subtitle,
  engine,
  extraLabel,
  extraItems,
}: EngineCardProps) {
  return (
    <section className="flex flex-col rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="text-base font-semibold text-slate-900">{title}</h3>
          <p className="text-xs text-slate-500">{subtitle}</p>
        </div>
        <span className="rounded-lg bg-slate-100 px-2.5 py-1 text-sm font-semibold text-slate-800">
          {formatPercent(engine.score)}
        </span>
      </div>

      <div className="mt-3">
        <div className="mb-1 flex justify-between text-xs text-slate-500">
          <span>Risk Score ({engine.score.toFixed(2)})</span>
          <span>Engine Confidence: {formatPercent(engine.confidence)}</span>
        </div>
        <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
          <div
            className={`h-full rounded-full transition-all duration-300 ${scoreBarColor(engine.score)}`}
            style={{ width: formatPercent(engine.score) }}
          />
        </div>
      </div>

      <div className="mt-4 flex-1">
        <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
          Indicators
        </h4>
        {engine.indicators.length > 0 ? (
          <ul className="mt-2 space-y-1.5 text-sm text-slate-700">
            {engine.indicators.map((indicator, index) => (
              <li key={`${index}-${indicator}`} className="flex items-start gap-2">
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-slate-400" />
                <span>{indicator}</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-2 text-sm text-slate-400">No indicators reported.</p>
        )}
      </div>

      {extraItems && extraItems.length > 0 && (
        <div className="mt-4 border-t border-slate-100 pt-3">
          <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            {extraLabel}
          </h4>
          <ul className="mt-1.5 space-y-1 text-xs text-slate-600">
            {extraItems.map((item, index) => (
              <li key={`${index}-${item}`} className="flex items-start gap-2">
                <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-amber-500" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  )
}

function App() {
  const [jobId, setJobId] = useState<string | null>(null)
  const [status, setStatus] = useState<UiStatus>('idle')
  const [result, setResult] = useState<AnalysisResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const fileInputRef = useRef<HTMLInputElement | null>(null)

  useEffect(() => {
    if (status !== 'polling' || !jobId) {
      return
    }

    let isCancelled = false

    const pollOnce = async () => {
      try {
        const job = await fetchJobStatus(jobId)
        if (isCancelled) return

        if (job.status === 'completed' && job.result) {
          setResult(job.result)
          setStatus('completed')
        } else if (job.status === 'failed') {
          setError(job.error || 'Email analysis failed.')
          setStatus('failed')
        }
      } catch (err) {
        if (isCancelled) return
        setError(
          err instanceof Error ? err.message : 'Failed to poll job status.',
        )
        setStatus('failed')
      }
    }

    const intervalId = window.setInterval(() => {
      void pollOnce()
    }, POLL_INTERVAL_MS)

    return () => {
      isCancelled = true
      window.clearInterval(intervalId)
    }
  }, [status, jobId])

  const handleFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0] ?? null
    setSelectedFile(file)
    setError(null)
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!selectedFile) {
      setError('Please select an .eml file to analyze.')
      return
    }

    if (!selectedFile.name.toLowerCase().endsWith('.eml')) {
      setError('Only .eml email files are supported.')
      return
    }

    setError(null)
    setResult(null)
    setStatus('uploading')

    try {
      const response = await uploadEmailForAnalysis(selectedFile)
      setJobId(response.job_id)
      setStatus('polling')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to upload email.')
      setStatus('failed')
    }
  }

  const handleReset = () => {
    setJobId(null)
    setStatus('idle')
    setResult(null)
    setError(null)
    setSelectedFile(null)
    if (fileInputRef.current) {
      fileInputRef.current.value = ''
    }
  }

  const isBusy = status === 'uploading' || status === 'polling'
  const verdictStyle = result ? VERDICT_STYLES[result.verdict] : null

  return (
    <div className="min-h-screen bg-slate-50 px-4 py-10 text-slate-900">
      <main className="mx-auto flex w-full max-w-4xl flex-col items-center">
        <header className="mb-8 text-center">
          <span className="inline-flex items-center rounded-full bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-700 ring-1 ring-indigo-200">
            Dual-Engine NLP + Vision Analysis
          </span>
          <h1 className="mt-3 text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">
            Phishing Detector
          </h1>
          <p className="mt-2 max-w-xl text-sm text-slate-600">
            Upload a raw <code className="rounded bg-slate-200/70 px-1.5 py-0.5 text-xs font-medium">.eml</code> email file to inspect headers, links, and rendered HTML layout for phishing and brand impersonation.
          </p>
        </header>

        {status !== 'completed' || !result || !verdictStyle ? (
          <section className="w-full max-w-lg rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
            <form onSubmit={handleSubmit} className="space-y-5">
              <div>
                <label
                  htmlFor="eml-file-input"
                  className="block text-sm font-medium text-slate-700"
                >
                  Email File (.eml)
                </label>
                <input
                  id="eml-file-input"
                  ref={fileInputRef}
                  type="file"
                  accept=".eml"
                  disabled={isBusy}
                  onChange={handleFileChange}
                  className="mt-2 block w-full cursor-pointer rounded-xl border border-dashed border-slate-300 bg-slate-50 px-4 py-5 text-sm text-slate-600 file:mr-4 file:cursor-pointer file:rounded-lg file:border-0 file:bg-indigo-600 file:px-4 file:py-2 file:text-sm file:font-semibold file:text-white hover:border-indigo-400 hover:file:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
                />
                {selectedFile && (
                  <p className="mt-2 text-xs text-slate-500">
                    Selected: <span className="font-medium text-slate-700">{selectedFile.name}</span>{' '}
                    ({(selectedFile.size / 1024).toFixed(1)} KB)
                  </p>
                )}
              </div>

              {error && (
                <div
                  role="alert"
                  className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800"
                >
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={isBusy || !selectedFile}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-300"
              >
                {isBusy && (
                  <span
                    aria-hidden="true"
                    className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent"
                  />
                )}
                {status === 'uploading'
                  ? 'Uploading email...'
                  : status === 'polling'
                    ? 'Analyzing with Text & Vision engines...'
                    : 'Analyze Email'}
              </button>

              {status === 'polling' && jobId && (
                <p className="text-center text-xs text-slate-500">
                  Job <code className="font-mono">{jobId}</code> is running in parallel...
                </p>
              )}
            </form>
          </section>
        ) : (
          <div className="w-full space-y-6">
            <section
              className={`rounded-2xl border p-6 shadow-sm ${verdictStyle.banner}`}
            >
              <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
                <div>
                  <div className="flex items-center gap-3">
                    <span
                      className={`rounded-lg px-3 py-1 text-xs font-bold tracking-wider ${verdictStyle.badge}`}
                    >
                      {verdictStyle.label}
                    </span>
                    <span className="text-sm font-medium opacity-80">
                      Overall Confidence: {formatPercent(result.confidence)}
                    </span>
                  </div>
                  <p className="mt-2 text-sm opacity-90">
                    {verdictStyle.description}
                  </p>
                </div>

                <button
                  type="button"
                  onClick={handleReset}
                  className="shrink-0 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-semibold text-slate-800 shadow-sm transition hover:bg-slate-100"
                >
                  Analyze another email
                </button>
              </div>

              <div className="mt-4 h-2.5 w-full overflow-hidden rounded-full bg-white/70">
                <div
                  className={`h-full rounded-full transition-all duration-300 ${verdictStyle.bar}`}
                  style={{ width: formatPercent(result.confidence) }}
                />
              </div>
            </section>

            <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
              <EngineCard
                title="Text Engine (NLP)"
                subtitle="Headers, body language, links & pre-checks"
                engine={result.text_result}
                extraLabel="Deterministic Pre-Check Flags"
                extraItems={result.deterministic.flags}
              />
              <EngineCard
                title="Vision Engine (CV)"
                subtitle="Headless Chromium render & visual impersonation"
                engine={result.vision_result}
              />
            </div>

            {result.indicators.length > 0 && (
              <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <h3 className="text-sm font-semibold text-slate-900">
                  Merged Signal Feed
                </h3>
                <ul className="mt-3 flex flex-wrap gap-2">
                  {result.indicators.map((indicator, index) => {
                    const isText = indicator.startsWith('Text:')
                    return (
                      <li
                        key={`${index}-${indicator}`}
                        className={`rounded-lg px-2.5 py-1 text-xs font-medium ${
                          isText
                            ? 'bg-indigo-50 text-indigo-800 ring-1 ring-indigo-200'
                            : 'bg-purple-50 text-purple-800 ring-1 ring-purple-200'
                        }`}
                      >
                        {indicator}
                      </li>
                    )
                  })}
                </ul>
              </section>
            )}
          </div>
        )}
      </main>
    </div>
  )
}

export default App
