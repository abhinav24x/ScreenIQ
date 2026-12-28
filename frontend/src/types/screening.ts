export type SimpleType = 'yes_no' | 'multiple_choice' | 'numeric' | 'short_text' | 'long_text'
export type AnswerType = SimpleType | 'structured'
export type Signal = 'general' | 'experience_years' | 'banking_experience' | 'rotating_shifts' | 'weekends' | 'salary' | 'language' | `criterion:${string}`

export interface EligibilityCriterion {
  id: string
  label: string
  source_quote: string
  assessment: 'review' | 'confirmation' | 'minimum_years'
  minimum_years: number | null
  approved: boolean
}

export interface Rules {
  require_rotating_shifts: boolean
  require_weekends: boolean
  min_experience_years: number | null
  banking_min_years: number | null
  allow_freshers: boolean | null
  salary_ceiling: number | null
  required_language: string | null
  criteria: EligibilityCriterion[]
}
export interface Requirements {
  openings: number
  mandatory: string[]
  preferred: string[]
  experience: string
  availability: string
  salary_requested: boolean
  languages: string[]
  behavioural: string[]
  max_questions: number
  ambiguities: string[]
  proposed_interpretation: string
  ambiguity_resolution: string
  inappropriate_criteria: string[]
  rules: Rules
}
export interface QuestionField { key: string; label: string; answer_type: SimpleType; signal: Signal; options: string[] }
export interface QuestionInput {
  text: string
  answer_type: AnswerType
  options: string[]
  signal: Signal
  branch: { question_position: number; equals: boolean | string | number } | null
  fields: QuestionField[]
}
export interface QuestionCoverageGap { signal: Signal; label: string; answer_type: SimpleType }
export interface QuestionValidation { ready: boolean; missing_rules: QuestionCoverageGap[] }
export interface Question extends QuestionInput { id: string; position: number }
export interface JobInput { title: string; company: string; location: string; brief: string; requirements: Requirements }
export interface Job extends JobInput { id: string; status: 'draft' | 'published'; is_demo: boolean; created_at: string; questions: Question[] }
export interface AIStatus {
  provider: 'groq' | 'development'
  model: string | null
  fallback_provider?: 'gemini' | null
  fallback_model?: string | null
  question_safety_max?: number
}
export interface DraftResult extends AIStatus { job: Job }
export interface Check { rule: string; state: 'pass' | 'fail' | 'missing' | 'review'; reason: string; evidence: Record<string, unknown> }
export interface QualityAssessment { quality: string; assessment: string; evidence: string[]; support: 'supported' | 'limited' | 'unclear' }
export interface Finding { description: string; evidence: string }
export interface AnswerAssessment {
  source_id: string; relevance: 'relevant' | 'partially_relevant' | 'irrelevant' | 'uncertain'; relevance_reason: string
  qualities: QualityAssessment[]; strengths: Finding[]; concerns: Finding[]; missing_information: string[]
  uncertainty: 'low' | 'medium' | 'high'; recommendation: 'recruiter_review' | 'clarify_with_candidate'
}
export interface QualitativeReport {
  status: 'pending' | 'complete' | 'not_applicable'; provider?: string; model?: string | null; evaluated_at?: string
  reason?: string; relevance_score?: number
  relevance_summary?: { relevant: number; partially_relevant: number; irrelevant: number; uncertain: number }
  assessments: AnswerAssessment[]; sources?: { source_id: string; question: string }[]
}
export interface Report {
  integrity?: IntegrityReport
  outcome: 'meets' | 'does_not_meet' | 'needs_review' | 'insufficient_information'
  checks: Check[]
  complete: boolean
  completion?: { answered: number; total: number; percentage: number; minimum_percent: number; meets_threshold: boolean }
  responses: { question_id: string; question: string; answer: unknown }[]
  facts?: Partial<Record<Signal, boolean | number | string>>
  qualitative?: QualitativeReport
}
export interface AnswerActivity {
  paste_count: number
  largest_paste_characters: number | null
  displayed_at: string
  first_interaction_at: string | null
  submitted_at: string
}
export interface IntegrityReport {
  label: 'No indicators detected' | 'Activity detected' | 'Review recommended'
  total_paste_events: number
  questions: { question_id: string; paste_count: number; paste_detected: boolean; response_seconds: number | null; interaction_seconds: number | null; flags: { code: string; reason: string }[] }[]
  session_flags: { code: string; reason: string; question_ids: string[] }[]
}
export interface Candidate { id: string; name: string; job_id: string; status: string; created_at: string; submitted_at: string | null; report: Report | null }
export interface CandidateWithJob extends Candidate {
  jobTitle: string
  isDemo: boolean
  jobCreatedAt: string
  questionFieldLabels: Record<string, Record<string, string>>
}
export interface DemoResult { job_id: string; title: string; evaluation_provider: 'development'; candidates: { id: string; name: string; outcome: Report['outcome'] }[] }

export interface ScreeningInfo { id: string; title: string; company: string; location: string; question_count: number }
export interface PublicField { key: string; label: string; answer_type: SimpleType; options: string[] }
export interface PublicQuestion { id: string; text: string; answer_type: AnswerType; options: string[]; fields: PublicField[] }
export interface SessionMessage { question_id: string; question: string; answer: boolean | number | string | null | Record<string, boolean | number | string | null>; field_labels: Record<string, string> }
export interface ScreeningSession { id: string; job_id: string; job_title: string; status: 'in_progress' | 'complete'; answered: number; submitted?: number; total: number; next_question: PublicQuestion | null; messages: SessionMessage[] }

export const emptyQuestion = (): QuestionInput => ({ text: '', answer_type: 'long_text', options: [], signal: 'general', branch: null, fields: [] })
export const questionInput = ({ text, answer_type, options, signal, branch, fields }: Question): QuestionInput =>
  ({ text, answer_type, options, signal, branch, fields })
