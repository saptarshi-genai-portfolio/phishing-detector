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
    banner: 'verdict-banner--phishing',
    badge: 'verdict-badge--phishing',
    bar: 'verdict-bar--phishing',
    label: 'PHISHING',
    description:
      'High-confidence phishing indicators detected. Do not click links or enter credentials.',
  },
  SUSPICIOUS: {
    banner: 'verdict-banner--suspicious',
    badge: 'verdict-badge--suspicious',
    bar: 'verdict-bar--suspicious',
    label: 'SUSPICIOUS',
    description:
      'Multiple suspicious signals detected across engines. Verify sender authenticity before acting.',
  },
  LIKELY_SAFE: {
    banner: 'verdict-banner--safe',
    badge: 'verdict-badge--safe',
    bar: 'verdict-bar--safe',
    label: 'LIKELY SAFE',
    description:
      'No strong phishing or visual impersonation indicators were detected.',
  },
}

function formatPercent(value: number): string {
  return `${Math.round(Math.max(0, Math.min(1, value)) * 100)}%`
}

function scoreBarColor(score: number): string {
  if (score > 0.8) return 'verdict-bar--phishing'
  if (score > 0.5) return 'verdict-bar--suspicious'
  return 'verdict-bar--safe'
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
    <section className="theme-card flex flex-col rounded-xl p-5 shadow-sm">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="text-base font-semibold">{title}</h3>
          <p className="theme-text-subtle text-xs">{subtitle}</p>
        </div>
        <span className="theme-score-pill rounded-lg px-2.5 py-1 text-sm font-semibold">
          {formatPercent(engine.score)}
        </span>
      </div>

      <div className="mt-3">
        <div className="theme-text-subtle mb-1 flex justify-between text-xs">
          <span>Risk Score ({engine.score.toFixed(2)})</span>
          <span>Engine Confidence: {formatPercent(engine.confidence)}</span>
        </div>
        <div className="theme-progress-track h-2 w-full overflow-hidden rounded-full">
          <div
            className={`h-full rounded-full transition-all duration-300 ${scoreBarColor(engine.score)}`}
            style={{ width: formatPercent(engine.score) }}
          />
        </div>
      </div>

      <div className="mt-4 flex-1">
        <h4 className="theme-text-subtle text-xs font-semibold uppercase tracking-wide">
          Indicators
        </h4>
        {engine.indicators.length > 0 ? (
          <ul className="theme-text-body mt-2 space-y-1.5 text-sm">
            {engine.indicators.map((indicator, index) => (
              <li key={`${index}-${indicator}`} className="flex items-start gap-2">
                <span className="theme-dot-muted mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full" />
                <span>{indicator}</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="theme-text-faint mt-2 text-sm">No indicators reported.</p>
        )}
      </div>

      {extraItems && extraItems.length > 0 && (
        <div className="theme-card-divider mt-4 pt-3">
          <h4 className="theme-text-subtle text-xs font-semibold uppercase tracking-wide">
            {extraLabel}
          </h4>
          <ul className="theme-text-muted mt-1.5 space-y-1 text-xs">
            {extraItems.map((item, index) => (
              <li key={`${index}-${item}`} className="flex items-start gap-2">
                <span className="theme-dot-warning mt-1.5 h-1 w-1 shrink-0 rounded-full" />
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
    <div className="theme-page min-h-screen flex items-center justify-center px-4 py-10">
      <main className="mx-auto flex w-full max-w-4xl flex-col items-center">
        <header className="mb-8 text-center">
          <span className="theme-badge-accent inline-flex items-center rounded-full px-3 py-1 text-xs font-medium">
            Dual-Engine NLP + Vision Analysis
          </span>
          <h1 className="mt-3 text-3xl font-bold tracking-tight sm:text-4xl text-[var(--color-primary-text)]">
            Phishing Detector
          </h1>
          <p className="mb-4 max-w-xl text-sm text-[var(--color-primary)]">By Webguru Infosystems</p>
          <p className="theme-text-muted mb-0 max-w-xl text-sm">
            Upload a raw <code className="theme-inline-code rounded px-1.5 py-0.5 text-xs font-medium">.eml</code> email file to inspect headers, links, and rendered HTML layout for phishing and brand impersonation.
          </p>
        </header>

        {status !== 'completed' || !result || !verdictStyle ? (
          <section className="theme-card w-full max-w-lg rounded-2xl p-6 shadow-sm sm:p-8">
            <form onSubmit={handleSubmit} className="space-y-5">
              <div>
                <label
                  htmlFor="eml-file-input"
                  className="theme-text-body block text-sm font-medium"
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
                  className="theme-file-input mt-2 block w-full cursor-pointer rounded-xl px-4 py-5 text-sm"
                />
                {selectedFile && (
                  <p className="theme-text-subtle mt-2 text-xs">
                    Selected: <span className="theme-text-body font-medium">{selectedFile.name}</span>{' '}
                    ({(selectedFile.size / 1024).toFixed(1)} KB)
                  </p>
                )}
              </div>

              {error && (
                <div
                  role="alert"
                  className="theme-alert-error rounded-xl px-4 py-3 text-sm"
                >
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={isBusy || !selectedFile}
                className="theme-btn-primary flex w-full items-center justify-center gap-2 rounded-xl px-5 py-3 text-sm font-semibold shadow-sm transition"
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
                <p className="theme-text-subtle text-center text-xs">
                  Job <code className="font-mono">{jobId}</code> is running in parallel...
                </p>
              )}
            </form>
          </section>
        ) : (
          <div className="w-full space-y-6">
            <section
              className={`rounded-2xl p-6 shadow-sm ${verdictStyle.banner}`}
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
                  className="theme-btn-secondary shrink-0 rounded-xl px-4 py-2.5 text-sm font-semibold shadow-sm transition"
                >
                  Analyze another email
                </button>
              </div>

              <div className="theme-progress-track--verdict mt-4 h-2.5 w-full overflow-hidden rounded-full">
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
              <section className="theme-card rounded-xl p-5 shadow-sm">
                <h3 className="text-sm font-semibold">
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
                            ? 'theme-tag-text'
                            : 'theme-tag-vision'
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
