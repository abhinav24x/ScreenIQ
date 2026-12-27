# Test results

## Stage 1

The initial attempts could not start because Python and npm were unavailable. After installing Python 3.12.10 and Node.js 26.15.1 and installing project dependencies, the health endpoint test passed (1 test). The test emitted a Starlette deprecation warning concerning its HTTP test client. The frontend TypeScript and Vite production build passed.

## Stage 2

`python -m pytest -q` from `backend/` passed 8 tests. Coverage includes publishing, answer submission, conditional branching, question limits, experience exceptions, fresher policy, missing information and the three fictional outcomes. One Starlette test-client deprecation warning remains. The first Stage 2 run passed 4 tests before the additional cases were added.

The grouped-field test subsequently failed on nested response validation. The candidate response now explicitly selects public field properties. The final run is recorded below.

Final run: 9 passed, 1 warning. The grouped-field integration test now passes through publishing, submission and report generation.

## Stage 3

Live Groq extraction and generation succeeded on a synthetic technical writer example. Local tests cover development mode, a different role with mocked Groq responses, missing keys, malformed output, age criteria and local amount handling. A test fixture initially failed because its HTTP response lacked a request. The fixture was corrected. See the final test run below.

Final run: 16 passed, 1 Starlette test-client deprecation warning.

## Stage 4

The TypeScript and Vite production build passed. Browser verification in isolated development mode confirmed dashboard rendering, API connection, draft creation, question generation, preview rendering and saving an edited question. The temporary preview database was removed after verification.

The first frontend build failed on `replaceAll` under the configured TypeScript library target. Replacing it with compatible expressions fixed the build. Final backend run: 17 passed, 1 Starlette deprecation warning.

## Stage 5

The frontend production build passed. The backend suite passed 18 tests with one Starlette deprecation warning. Browser verification used a fictional screening in an isolated database. Starting a screening, saving answers, resuming after refresh, following a conditional question and displaying completion all succeeded. The isolated database was removed afterward.

## Stage 6

The frontend production build passed. The backend suite passed 22 tests with one Starlette deprecation warning. A live Groq evaluation succeeded on a fictional response. Browser verification confirmed that a development-mode assessment appears alongside a failed mandatory check. The isolated preview database was removed and the verification servers were stopped.

## Stage 7

The Larkfield integration test verified all three expected outcomes, five approved questions, the banking exception and ambiguous salary review. It also verified that the demo makes no Groq calls. Browser testing confirmed the demo results and unrelated-brief editor. Temporary databases and servers were removed or stopped.

The first live unrelated-brief attempt returned HTTP 503. A subsequent attempt exposed an incompatible generated signal and returned HTTP 422. The prompt and bounded validation retry were corrected. The final live synthetic Data Analyst flow completed extraction, generation, publication, submission and Groq evaluation. The final automated run passed 24 tests with one Starlette deprecation warning.

## Stage 8

The frontend production build passed. A combined-hosting smoke test served the built homepage, JavaScript asset, candidate route and API health response. The backend suite passed 26 tests with one Starlette test-client deprecation warning. The dependency lock was corrected after an offline install check caught two transcription errors. The repeat install and `pip check` passed.

Docker was unavailable, so the container image and Compose startup were not executed. Local combined hosting was verified independently.

## Exercise acceptance follow-up

The previous Larkfield integration test expected the clear-yes candidate to remain `needs_review`, which contradicted the exercise's required yes/no/awkward demo. The fixed fictional Candidate A now has an explicitly labelled scripted relevance result and passes with a 100 relevance score; Candidate B remains a clear no and Candidate C remains needs review. This fixture-only treatment does not change live evaluation or development-mode uncertainty for other candidates. Final follow-up run: backend 113 passed, with one Starlette/httpx deprecation warning; frontend TypeScript and Vite production build passed.
