export type Verdict = 'PHISHING' | 'SUSPICIOUS' | 'LIKELY_SAFE'

export type BackendJobStatus = 'pending' | 'running' | 'completed' | 'failed'

export interface EngineResult {
  score: number
  indicators: string[]
  confidence: number
}

export interface DeterministicResult {
  score?: number
  flags?: string[]
}

export interface AnalysisResult {
  verdict: Verdict
  confidence: number
  indicators: string[]
  text_result: EngineResult
  vision_result: EngineResult
  deterministic: DeterministicResult
}

export interface AnalyzeResponse {
  job_id: string
  status: 'pending'
}

export interface JobStatusResponse {
  job_id: string
  status: BackendJobStatus
  result: AnalysisResult | null
  error: string | null
}

const RAW_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
export const API_BASE_URL = RAW_BASE_URL.replace(/\/+$/, '')

async function extractErrorMessage(response: Response): Promise<string> {
  try {
    const payload = (await response.json()) as { detail?: string }
    if (payload.detail) {
      return payload.detail
    }
  } catch {
    // Ignore non-JSON error payloads
  }
  return `Request failed with status ${response.status}`
}

/**
 * Upload an .eml file to POST /analyze and return the queued job descriptor.
 */
export async function uploadEmailForAnalysis(
  file: File,
): Promise<AnalyzeResponse> {
  const formData = new FormData()
  formData.append('file', file)

  const response = await fetch(`${API_BASE_URL}/analyze`, {
    method: 'POST',
    body: formData,
  })

  if (!response.ok) {
    throw new Error(await extractErrorMessage(response))
  }

  return (await response.json()) as AnalyzeResponse
}

/**
 * Poll GET /jobs/{jobId} for current pipeline status and analysis results.
 */
export async function fetchJobStatus(
  jobId: string,
): Promise<JobStatusResponse> {
  const response = await fetch(
    `${API_BASE_URL}/jobs/${encodeURIComponent(jobId)}`,
  )

  if (!response.ok) {
    throw new Error(await extractErrorMessage(response))
  }

  return (await response.json()) as JobStatusResponse
}

