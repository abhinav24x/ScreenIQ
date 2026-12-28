import type { AIStatus, AnswerActivity, Candidate, CandidateWithJob, DemoResult, DraftResult, Job, JobInput, QuestionInput, QuestionValidation, ScreeningInfo, ScreeningSession } from '../types/screening'
import type { AnswerValue } from '../components/Preview'

const baseUrl = (import.meta.env.VITE_API_BASE_URL || (import.meta.env.DEV ? 'http://localhost:8000' : window.location.origin)).replace(/\/+$/, '')

export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message) }
}

async function request<T>(path: string, method = 'GET', body?: unknown, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${baseUrl}/api${path}`, {
    method, signal, headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (!response.ok) {
    let detail = `API returned ${response.status}`
    try {
      const data = await response.json()
      if (typeof data.detail === 'string') detail = data.detail
      else if (Array.isArray(data.detail)) detail = data.detail.map((item: { msg?: string }) => item.msg || 'Invalid input').join('; ')
    } catch { /* Preserve the status when the response is not JSON. */ }
    throw new ApiError(detail, response.status)
  }
  return response.json() as Promise<T>
}

export interface HealthResponse {
  status: string
  service: string
}

export async function getHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return request('/health', 'GET', undefined, signal)
}

export const api = {
  jobs: () => request<Job[]>('/jobs'),
  job: (id: string) => request<Job>(`/jobs/${id}`),
  updateJob: (id: string, body: JobInput) => request<Job>(`/jobs/${id}`, 'PUT', body),
  analyze: (brief: string) => request<DraftResult>('/briefs/analyze', 'POST', { brief }),
  reanalyze: (id: string) => request<DraftResult>(`/jobs/${id}/analyze`, 'POST'),
  generate: (id: string, questions: QuestionInput[]) => request<DraftResult>(`/jobs/${id}/generate-questions`, 'POST', { questions }),
  questions: (id: string, questions: QuestionInput[]) => request<Job>(`/jobs/${id}/questions`, 'PUT', { questions }),
  questionValidation: (id: string) => request<QuestionValidation>(`/jobs/${id}/question-validation`),
  publish: (id: string) => request<Job>(`/jobs/${id}/publish`, 'POST'),
  candidates: (id: string) => request<Candidate[]>(`/jobs/${id}/candidates`),
  candidate: (id: string) => request<Candidate>(`/candidates/${id}`),
  evaluateCandidate: (id: string) => request<Candidate>(`/candidates/${id}/evaluate`, 'POST'),
  checkCompletion: (id: string) => request<Candidate>(`/candidates/${id}/check-completion`, 'POST'),
  aiStatus: () => request<AIStatus>('/ai/status'),
  runDemo: () => request<DemoResult>('/demos/larkfield', 'POST'),
  screeningInfo: (id: string) => request<ScreeningInfo>(`/screenings/${id}`),
  startScreening: (id: string, name: string) => request<ScreeningSession>(`/screenings/${id}`, 'POST', { name }),
  application: (id: string) => request<ScreeningSession>(`/applications/${id}`),
  answer: (id: string, question_id: string, value: AnswerValue, activity?: AnswerActivity) => request<ScreeningSession>(`/applications/${id}/answers`, 'POST', { question_id, value, activity }),
  finish: (id: string) => request<ScreeningSession>(`/applications/${id}/finish`, 'POST'),
  allCandidates: async (jobs: Job[]): Promise<CandidateWithJob[]> => (await Promise.all(jobs.map(async job =>
    (await api.candidates(job.id)).map(candidate => ({
      ...candidate,
      jobTitle: job.title,
      isDemo: job.is_demo,
      jobCreatedAt: job.created_at,
      questionFieldLabels: Object.fromEntries((job.questions || []).map(question => [
        question.id, Object.fromEntries((question.fields || []).map(field => [field.key, field.label])),
      ])),
    })) ))).flat(),
}
