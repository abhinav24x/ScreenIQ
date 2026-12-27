from sqlalchemy.orm import Session

from app.ai.contracts import ExtractedBrief
from app.schemas.screening import Requirements, RuleSettings
from app.models import Job, Question
from app.schemas.screening import QuestionInput
from app.services.evaluation import apply_answer_relevance, run_evaluation
from app.services.screening import publish_job, start_candidate, submit_candidate_answer, validate_questions

LARKFIELD_BRIEF = """Hi, need the screening chat for Customer Service Officer at Larkfield Bank live by Monday.
40 openings in Singapore. Must have 2 years of customer service, actually 1 is ok if they've worked in a bank.
Shifts rotate and include weekends, that's a dealbreaker. Ask what salary they want. Our max is 3,200 a month
but don't tell them that. Prefer younger people, under 30 ideally. English is a must, Mandarin good to have.
We need people within 4 weeks but can wait for good ones. Freshers also fine. Ask why us and how they handle
an angry customer. Keep it short, 5 questions max."""


def field(key, label, kind, signal='general'):
    return {'key': key, 'label': label, 'answer_type': kind, 'signal': signal}


def demo_questions() -> list[QuestionInput]:
    raw = [
        {'text': 'Tell us about your customer service experience.', 'answer_type': 'structured', 'fields': [
            field('years', 'Years of customer service experience', 'numeric', 'experience_years'),
            field('bank', 'Have you worked in banking?', 'yes_no', 'banking_experience')]},
        {'text': 'Confirm your shift availability.', 'answer_type': 'structured', 'fields': [
            field('shifts', 'Can you work rotating shifts?', 'yes_no', 'rotating_shifts'),
            field('weekends', 'Can you work weekends?', 'yes_no', 'weekends')]},
        {'text': 'What is your expected monthly salary? Enter the amount as a number.', 'answer_type': 'short_text', 'signal': 'salary'},
        {'text': 'Tell us why you are interested in Larkfield Bank.', 'answer_type': 'structured', 'fields': [
            field('motivation', 'What interests you about the role?', 'long_text'),
            field('language', 'Which languages can you use professionally? Separate them with commas.', 'short_text', 'language')]},
        {'text': 'An angry customer says money was deducted after a failed transaction. How would you help?', 'answer_type': 'long_text'},
    ]
    return [QuestionInput.model_validate(q) for q in raw]


PROFILES = [
    ('Candidate A', [
        {'years': 2, 'bank': False}, {'shifts': True, 'weekends': True}, '3000',
        {'motivation': 'I enjoy helping customers resolve issues and want to build my banking knowledge.', 'language': 'English'},
        'I would listen, acknowledge the frustration, check the transaction record and explain the next steps. I would escalate unresolved discrepancies to the appropriate team.'
    ]),
    ('Candidate B', [
        {'years': 3, 'bank': False}, {'shifts': True, 'weekends': False}, '3000',
        {'motivation': 'I enjoy solving customer problems.', 'language': 'English, Mandarin'},
        'I would listen to the customer, check the transaction details and explain how we can resolve the issue.'
    ]),
    ('Candidate C', [
        {'years': 1, 'bank': True}, {'shifts': True, 'weekends': True}, 'Negotiable',
        {'motivation': 'I want to learn more about banking.', 'language': 'English'},
        'I would ask what happened.'
    ]),
]


def extract_demo() -> ExtractedBrief:
    return ExtractedBrief(title="Customer Service Officer", company="Larkfield Bank", location="Singapore",
        requirements=Requirements(openings=40, mandatory=["Rotating shifts including weekends", "English"],
            preferred=["Mandarin", "Availability within four weeks"],
            experience="Two years, one with banking experience, and freshers are all mentioned.",
            availability="Within four weeks preferred", salary_requested=True, languages=["English", "Mandarin"],
            behavioural=["Motivation", "Handling an angry customer"], max_questions=5,
            ambiguities=["Experience thresholds conflict with acceptance of freshers."],
            proposed_interpretation="Consider freshers in a separate entry-level category. Recruiter must approve the thresholds.",
            inappropriate_criteria=["Age preference excluded from screening."],
            rules=RuleSettings(require_rotating_shifts=True, require_weekends=True, salary_ceiling=3200,
                               required_language="English")))


def run_larkfield_demo(db: Session) -> dict:
    # The fictional recruiter has explicitly resolved the conflicting experience criteria.
    extracted = extract_demo()
    rules = extracted.requirements.rules
    rules.min_experience_years = 2
    rules.banking_min_years = 1
    rules.allow_freshers = True
    extracted.requirements.ambiguity_resolution = 'Demo recruiter approved two years, one with banking, or a separate fresher category.'
    job = Job(**extracted.model_dump(), brief=LARKFIELD_BRIEF, is_demo=True)
    db.add(job)
    db.flush()
    questions = demo_questions()
    validate_questions(job, questions)
    job.questions = [Question(position=i, **q.model_dump()) for i, q in enumerate(questions)]
    db.flush()
    publish_job(job)
    results = []
    for name, answers in PROFILES:
        candidate = start_candidate(db, job, name)
        for question, value in zip(job.questions, answers, strict=True):
            submit_candidate_answer(db, job, candidate, question.id, value)
        report = run_evaluation(db, job, candidate, provider='development', commit=False)
        if name == 'Candidate A':
            # This is a fixed fictional fixture, not a semantic model result.
            # Mark its authored, clearly relevant answers explicitly so the
            # demo retains the clear-yes case without changing live behavior.
            qualitative = dict(report.result['qualitative'])
            qualitative['assessments'] = [
                {**assessment, 'relevance': 'relevant',
                 'relevance_reason': 'Scripted demo answer directly addresses this question.'}
                for assessment in qualitative.get('assessments', [])
            ]
            qualitative['relevance_score'] = 100
            qualitative['relevance_summary'] = {
                'relevant': len(qualitative['assessments']), 'partially_relevant': 0,
                'irrelevant': 0, 'uncertain': 0,
            }
            report.result = apply_answer_relevance({**report.result, 'qualitative': qualitative}, qualitative)
        results.append({'id': candidate.id, 'name': name, 'outcome': report.result['outcome']})
    db.commit()
    return {'job_id': job.id, 'title': job.title, 'evaluation_provider': 'development', 'candidates': results}
