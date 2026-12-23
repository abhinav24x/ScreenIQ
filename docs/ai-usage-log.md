# AI usage log

Stage 1 uses no runtime LLM calls. AI assisted with scaffolding the application and drafting the architecture. Record runtime prompts and observed AI mistakes as they occur in later stages.

## Stage 2 development mistake

The AI-assisted implementation initially passed nested recruiter field objects directly into the candidate response schema. The grouped-question integration test failed because the nested objects included internal signal fields. The service now explicitly constructs public fields, and the test was rerun after the correction. No Groq calls were involved.

## Stage 3 prompts and correction

The extraction and question-generation prompts are in `backend/app/ai/prompts.py`. They request structured JSON, distinguish preferences and mandatory requirements, and exclude age from screening. AI assisted implementation and test development. A generated HTTP test fixture lacked an attached request, causing `raise_for_status()` to fail. Adding the request to the fixture corrected the test.

Live Groq extraction and question generation were verified using a fictional technical writer role without confidential information. A live extraction initially returned a whole sentence as the title. The extraction prompt was updated to request the job title alone. The original confidential brief was not sent in the live test.

## Stage 6

The evaluation prompt is in `backend/app/ai/prompts.py` under `EVALUATION_PROMPT`. It requests relevant qualities, exact evidence, uncertainty and recruiter review. A live Groq call succeeded with a fictional customer-service response. Local tests cover invented evidence and preservation of failed mandatory checks. Development mode uses a labelled deterministic example.

## Stage 7

A live Data Analyst generation attempt returned an incompatible screening signal. The question prompt now specifies the signal/type mapping, and the API provides validation feedback for up to two regeneration attempts. A subsequent live synthetic flow completed through evaluation. The first live attempt also returned HTTP 503, with no provider detail captured by the initial test harness.

## Stage 8

AI assisted final documentation and local packaging. The initial dependency lock transcribed two versions incorrectly. An offline install check identified the mismatch. The lock was corrected against the installed environment and the dependency check passed. No new Groq calls were made in this stage.
