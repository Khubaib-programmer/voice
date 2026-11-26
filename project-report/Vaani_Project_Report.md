# VAANI — AI Voice Translator
## Design, Implementation, Dataset, Evaluation and Deployment Report

**Final-year undergraduate project report**  
**Project snapshot:** 17 November 2026  
**Prepared from:** source code, repository documentation, committed model artifacts and evaluation records in the Vaani repository  
**Supported languages:** Hindi (`hi`), English (`en`), Tamil (`ta`) and Odia (`or`)

> **Academic submission note.** Complete the institution-specific title page, student details, supervisor, certificate, declaration, acknowledgement and approval fields before submission. Those items are intentionally placeholders because no personal or institutional details were supplied.

---

## Abstract

Vaani is a web application for translating typed text and recorded speech among Hindi, English, Tamil and Odia. Its defining academic component is an independently implemented language-identification service based on character-level TF–IDF features and linear classifiers. The browser sends text to an Express API; the API asks a separately deployed FastAPI service to identify the source language, then uses the Groq chat-completion provider to translate. Recorded audio follows a parallel path through Groq Whisper transcription, after which the same custom classifier detects the transcription language. Browser speech synthesis reads the translated text when a matching device voice exists.

The report documents the system architecture, data preparation, model evaluation, application behavior, privacy boundaries, security controls, tests, deployment configuration and limitations. The primary language-identification experiment used 5,000 unique real-source text rows after Unicode normalization and exact duplicate removal. No synthetic augmentation was included. English has no romanized category because English is already written in Latin script; verified Odia code-mixed training data is unavailable and is not fabricated. In the recorded held-out evaluation, Linear SVM achieved 96.90% accuracy and 0.9676 macro F1, compared with 96.30% and 0.9610 for Logistic Regression. These are language-classification metrics, not translation-quality or end-to-end application metrics. Confidence-based rejection is evaluated separately and reduces false acceptance on a held-out set of other Indic languages, with a corresponding reduction in known-language coverage.

The implementation uses a React and TypeScript frontend, a Node.js and Express API, a Python and FastAPI ML service, scikit-learn, PostgreSQL and Prisma. Authentication uses bcrypt password hashing and a signed HTTP-only cookie. Translation history is disabled in the active application; the present Prisma user model does not store transcripts or translations. The final section distinguishes verified automated checks from live-provider, device-dependent and deployment claims that were not independently verified during preparation of this report.

**Keywords:** multilingual translation, Indic languages, language identification, character TF–IDF, Linear SVM, speech recognition, FastAPI, privacy-aware web application.

---

## Submission front matter

### Title page details to complete

| Field | Student/institution entry |
|---|---|
| Institution and department | `[Institution / Department]` |
| Degree and academic year | `[Degree / Academic Year]` |
| Student name and roll number | `[Student Name / Roll Number]` |
| Project supervisor | `[Supervisor Name / Designation]` |
| Submission date | `[Date]` |

### Declaration placeholder

`[Insert the institution-approved originality declaration, signed and dated by the student.]`

### Certificate placeholder

`[Insert the institution-approved project completion certificate, signed by the supervisor and department.]`

### Acknowledgement placeholder

`[Add acknowledgements for the supervisor, institution, data providers and contributors. Preserve dataset attribution in Chapter 7 and Appendix B.]`

### How to read this report

The report describes the repository snapshot and artifacts inspected on 17 November 2026. Provider model identifiers are configuration defaults and may change independently. Provider availability, voice inventory, hosting service state, pricing and account quotas are time-sensitive; this report does not claim a live service check unless explicitly stated. Implementation facts are based on checked-in source and documentation; evaluation numbers are taken from the committed experiment artifacts and audit documentation.

---

## Table of contents

1. Introduction and problem definition  
2. Objectives, scope and requirements  
3. Related technologies and design rationale  
4. System architecture  
5. Application workflows  
6. Frontend and user experience  
7. Dataset collection and preparation  
8. Custom language-identification methodology  
9. Experiments and results  
10. Backend, API and provider integration  
11. Authentication, privacy and data management  
12. Security and reliability  
13. Deployment and operations  
14. Testing and verification  
15. Limitations and ethical considerations  
16. Conclusion and future work  
17. References  
18. Appendices

---

# Chapter 1 — Introduction and problem definition

## 1.1 Background

People who use multiple languages often move between native scripts, romanized writing and code-mixed sentences. A translator interface that requires users to identify the source language before every request adds friction, especially for speech input. Vaani addresses this workflow by detecting the source language from text using a custom, locally hosted classifier, then translating into a user-selected target language. For speech, the application first obtains a transcript from a third-party speech-recognition provider and sends that text through the same language-identification and translation path.

## 1.2 Problem statement

The project problem is to build a usable web workflow for four languages while keeping source detection distinct from translation. The language identifier must recognize supported scripts and text styles, estimate how decisive its classification is, and reject unsupported or ambiguous input rather than silently mapping it to English. It must also be possible to inspect and reproduce the model evaluation without claiming that an external speech or translation model was trained by the project.

## 1.3 Proposed solution

Vaani combines a React browser client, an authenticated Express API, a FastAPI language-identification service and provider APIs. The custom classifier is a scikit-learn pipeline using character n-grams, compared as Logistic Regression and Linear SVM. Groq Whisper performs speech transcription; a Groq chat model performs translation; the browser Web Speech API performs speech synthesis. The ML API is separately addressable and has an automatic health-based warm-up path to account for cold starts.

## 1.4 Project contributions

1. A source-code implementation joining text, recording, language identification, translation and browser speech playback.
2. A custom four-language classifier using character-level features with script-aware checks and confidence-based rejection.
3. A reproducible data preparation and evaluation workflow with group-aware splits.
4. An audited, documented dataset that reports missing coverage rather than manufacturing samples.
5. An authenticated application whose active database schema does not persist transcripts, translations or translation history.
6. Deployment configuration for a Vercel frontend, Render API and Render ML service, with explicit caveats around cold starts and verification.

---

# Chapter 2 — Objectives, scope and requirements

## 2.1 Objectives

- Accept typed text and browser-recorded audio.
- Support source-language detection for Hindi, English, Tamil and Odia.
- Reject unknown, unsupported-script or ambiguous text.
- Translate to a user-selected supported target language.
- Provide transcript editing and browser speech playback where a suitable voice is installed.
- Keep user authentication while avoiding translation-history persistence.
- Preserve traceability of data sources, licenses, model artifacts and evaluation.

## 2.2 Functional scope

| Area | Implemented behavior |
|---|---|
| Account | Signup, login, current-user lookup and logout through authenticated API routes. |
| Text | Debounced source detection; translation is available after a valid detection and target choice. |
| Audio | Browser microphone capture via MediaRecorder; multipart audio upload to the backend; transcription through Groq Whisper; transcript and detection returned for editing. |
| Translation | Server-side source validation with the custom ML service, same-language prevention, then Groq chat completion. |
| Speech output | Browser SpeechSynthesis with target locale matching; playback controls depend on the browser voice inventory. |
| Warm-up | Frontend watches a backend ML status endpoint; backend polls the ML `/health` response and reports `starting`, `ready` or `unavailable`. |
| Persistence | Account data only. There is no active translation-history route/model/write path in the current application. |

## 2.3 Language and category scope

| Language | Code | Native-script examples | Romanized examples | Genuine code-mixed examples |
|---|---:|---:|---:|---:|
| Hindi | `hi` | 500 | 500 | 500 Hindi-dominant Hinglish |
| English | `en` | 500 Latin-script English | N/A | 500 English-dominant Hindi-English |
| Tamil | `ta` | 500 | 500 | 500 Tamil-English |
| Odia | `or` | 500 | 500 | 0; verified source data unavailable |

The data target is therefore 5,500 rows across applicable cells, not 6,000. The actual cleaned primary dataset has 5,000 unique rows because the Odia code-mixed cell is unfilled. English-only sentences are not labelled code-mixed.

## 2.4 Non-functional requirements

The interface should be responsive, provide actionable error states, protect credentials, validate incoming payloads, limit audio size, and support deployment with environment-based configuration. Model rejection should communicate a model score as a decision score rather than a probability. Outputs from external providers should not be represented as project-trained models.

## 2.5 Out of scope

The project does not perform token-level language segmentation within a sentence, create translations in the custom classifier, train Whisper, train a translation LLM, guarantee installed speech voices, or persist a conversation history. There is no claim of validated Odia speech-recognition performance.

---

# Chapter 3 — Related technologies and design rationale

## 3.1 Character-level text representation

Character n-grams are useful for language identification because spelling patterns, affixes, character sequences and script-specific forms can be informative even when word boundaries are unreliable. The project uses scikit-learn `TfidfVectorizer` with a character analyzer and n-gram range 2–5. TF–IDF weights reduce the influence of very common fragments while retaining character-pattern evidence. This can support both native-script and romanized forms, though romanization varies substantially across writers.

## 3.2 Linear classifiers

Logistic Regression provides class scores with a probabilistic interpretation under its fitted model assumptions. Linear SVM learns separating margins and is a strong sparse-text baseline. The system compares both using the same TF–IDF representation and chooses based on validation macro F1, then evaluates once on the held-out test split. The production LinearSVC decision output is converted to a normalized proxy for ranking/rejection; it is explicitly not a calibrated probability.

## 3.3 Application framework choices

React and TypeScript provide a typed interactive client. Vite provides local development and production bundling. Express handles REST endpoints, cookies, validation and provider orchestration. FastAPI exposes the Python model through a small JSON API and health endpoint. Prisma maps the account schema to PostgreSQL. These tools are used as framework components rather than claimed as novel research contributions.

## 3.4 External AI services

The inspected backend defaults to Groq Whisper model `whisper-large-v3` for speech transcription and `openai/gpt-oss-120b` for translation. Model defaults are configuration, not a guarantee of future provider availability. Calls require a backend-only Groq API key and are subject to provider policies, quota and pricing. Neither provider model is trained by this project. The custom Vaani model is used for source-language detection and is not replaced by an LLM.

---

# Chapter 4 — System architecture

## 4.1 Deployment and component view

The owner-provided production topology is Vercel for the React frontend, Render for the Express backend, Render for the FastAPI service, and PostgreSQL for account persistence. The exact live database host was not established from the inspected public documentation. The URLs supplied for frontend and both services are listed in Chapter 13; endpoint availability was not independently confirmed during report preparation.

```mermaid
flowchart LR
  U[User browser] -->|HTTPS UI| F[Vercel React frontend]
  F -->|credentialed REST| B[Render Express API]
  B -->|predict and health| M[Render FastAPI custom ML]
  B -->|Whisper and chat API| G[Groq provider]
  B -->|account records| D[(PostgreSQL via Prisma)]
  F -->|speech synthesis| S[Browser voice inventory]
```

**Figure 4.1.** Vaani deployment components and trust boundaries. Audio and text are sent to the backend/provider for processing; browser speech synthesis is performed on-device when an appropriate voice is available.

## 4.2 Component responsibilities

| Component | Responsibility | Main checked-in areas |
|---|---|---|
| React frontend | Authentication screens, translator workspace, recording, detection status, target selection, playback. | `frontend/src/App.tsx`, `frontend/src/lib/`, `frontend/src/components/` |
| Express API | Session routes, input validation, rate limits where configured, provider calls, translation orchestration. | `backend/src/app.ts`, `backend/src/routes/`, `backend/src/providers/` |
| ML service | Script classification, vectorization/model inference, thresholds and structured detection result. | `ml-service/src/indic_id/api.py`, `model.py`, `scripts.py` |
| PostgreSQL | User identity and password hash persistence via Prisma. | `backend/prisma/schema.prisma`, migrations |
| Groq | External speech-to-text and translation calls. | `backend/src/providers/groq.ts` |
| Browser SpeechSynthesis | Reads translated text with an installed locale voice; no server TTS request. | `frontend/src/lib/speech.ts` |

## 4.3 Detection response semantics

The ML API returns the accepted language (or unknown decision), candidate language, confidence score, confidence kind and script classification. For a LinearSVC result, confidence kind is a normalized decision-score proxy; it is not a probability. The client displays the source, model score and explanatory unknown state. The server independently calls the classifier for translation instead of trusting a client-supplied language label.

---

# Chapter 5 — Application workflows

## 5.1 Typed-text translation

```mermaid
flowchart TD
  A[User enters text] --> B[Frontend debounce]
  B --> C[POST /api/detect]
  C --> D[Express validates and calls FastAPI]
  D --> E[Custom char TF-IDF classifier]
  E --> F{Supported and decisive?}
  F -->|No| G[Show unknown or ambiguous; block translation]
  F -->|Yes| H[Show detected language and model score]
  H --> I[User selects target and translates]
  I --> J[POST /api/translate]
  J --> K[Express re-detects source and validates target]
  K --> L[Groq chat completion]
  L --> M[Return translation; browser displays result]
```

**Figure 5.1.** Text flow. Detection is custom-model inference; translation is a separate provider call. The source label is revalidated on the server at translation time.

## 5.2 Recorded-speech translation

```mermaid
flowchart LR
  A[Microphone permission] --> B[MediaRecorder captures audio]
  B --> C[Audio Blob multipart upload]
  C --> D[Express MIME and size validation]
  D --> E[Groq Whisper transcription]
  E --> F[FastAPI custom language detection]
  F --> G[Editable transcript in message input]
  G --> H[User confirms or edits]
  H --> I[Groq translation]
  I --> J[Translated text and browser playback]
```

**Figure 5.2.** Speech-to-translation flow. Whisper is not forced to a manually selected source language. Odia transcription is not represented as verified.

## 5.3 ML service warm-up

```mermaid
flowchart TD
  A[Frontend mounts] --> B[GET /api/ml/status]
  B --> C[Express requests FastAPI /health]
  C --> D{HTTP ok and model_loaded?}
  D -->|Yes| E[ready]
  D -->|No or timeout| F[starting or unavailable]
  F --> G[Bounded frontend retry backoff]
  G --> B
  H[Tab hidden] --> I[Pause and abort active poll]
  I --> J[Tab visible] --> B
```

**Figure 5.3.** Health-driven wake-up. It does not send a prediction request to warm the model. Frontend retry intervals are 3, 5, 8, 13 and 20 seconds; hiding the tab pauses polling, visibility resumes it, and unmount cleans up timers/listeners.

## 5.4 Translation speech playback

After successful translation, the client requests a voice matching the target locale (`hi-IN`, `en-IN`, `ta-IN` or `or-IN`, with language-code matching). It supports play, pause, resume and stop where browser speech synthesis supports them. It does not silently speak Indic content using an English voice. Missing target-language voices are shown as unavailable. Voice availability is device/browser-dependent.

---

# Chapter 6 — Frontend and user experience

## 6.1 Structure

The Vite application mounts a React `StrictMode` root. The main application includes authenticated and unauthenticated views, language selectors, source and output panels, recording controls, detection state and speech controls. `LanguageSelect` centralizes the four supported target options. Styling and responsive breakpoints are maintained in the existing frontend styles; this report does not describe a separate design system as a model feature.

## 6.2 Authentication interface

On load, the client checks the current-user endpoint. Signup and login use credentialed API requests; signed-in account identity is populated from authenticated user data. Logout calls the existing endpoint and clears client session state. The UI surfaces API, validation and authentication failures rather than pretending that a request succeeded.

## 6.3 Recording interface

The client requests microphone access, selects a supported MediaRecorder MIME type (WebM/Opus or Ogg/Opus when available), captures chunks and submits a Blob. Audio resources and tracks are released after stop/cancel/error. The backend accepts bounded WebM/Ogg uploads and forwards audio to Whisper. Permission denial, unsupported APIs and provider failures should remain explicit. End-to-end browser recording depends on actual browser permission and hardware; automated unit tests alone do not prove a physical microphone session.

## 6.4 Accessibility and responsive behavior

The interface uses labelled controls and status feedback; browser capabilities such as microphone access and speech voices still vary. Keyboard and screen-reader behavior should be checked on supported browsers before a formal accessibility conformance claim. Responsive CSS is present, but this report does not claim a full device-lab audit.

---

# Chapter 7 — Dataset collection and preparation

## 7.1 Dataset scope and actual count

The requested construction target was 500 examples per language/category cell, with English romanization marked not applicable. The actual cleaned dataset is 5,000 rows: 4,500 licensed-source text rows and 500 public-domain-source rows. There are zero synthetic augmentation rows. A target is not filled when verified source text is unavailable.

| Category | English | Hindi | Tamil | Odia | Total |
|---|---:|---:|---:|---:|---:|
| Native script / English Latin | 500 | 500 | 500 | 500 | 2,000 |
| Romanized Indic | N/A | 500 | 500 | 500 | 1,500 |
| Genuine code-mixed | 500 | 500 | 500 | 0 | 1,500 |
| **Language total** | **1,000** | **1,500** | **1,500** | **1,000** | **5,000** |

Odia code-mixed training data is unavailable in the verified selected sources. English-only rows remain English/native category rows and are not labelled mixed. Code-mixed labels are used only where both languages are represented in the text and source annotation supports that designation.

## 7.2 Sources and licensing

| Source | Use in dataset | License / attribution basis | Important qualification |
|---|---|---|---|
| AI4Bharat Bhasha-Abhijnaanam / Dakshina-derived pairs | Hindi, Tamil, Odia native and romanized text | Dakshina CC BY-SA 4.0; manually collected Odia examples documented as CC0-1.0 | Only text files needed for this preparation; no audio downloaded. Dataset manifest records actual selected sources/counts. |
| COMI-LINGUA | English-dominant Hindi-English and Hindi-dominant Hinglish | Repository source license CC BY-SA 4.0 used conservatively | Selected sentence-level samples had both language tags and at least two annotators. It does not provide Odia code-mixed rows in the selected set. |
| Tamil OffensEval / Dravidian code-mixing data | Tamil-English mixed samples | Source dataset card identifies CC BY 4.0 | Limited to the inspected split and filtered rows. |
| Project Gutenberg, *The Adventures of Sherlock Holmes* | English-only text | Public domain in the United States; Indian copyright term assessed as expired for this author/source | Territorial rules matter; the project documents the basis and source. Do not generalize this conclusion to all Gutenberg titles. |

Detailed source URLs, license notes, record counts, file sizes and preparation provenance appear in `docs/datasets.md` and `ml-service/artifacts/dataset-manifest.json`. Source row totals are not necessarily equal to selected training rows because cleaning and filtering occur before sampling. The Bhasha archive was 10,706,705 bytes; its JSON expanded to 66,171,773 bytes and contained 88,014 records. The merged selected TSV is 1,538,841 bytes (SHA-256 `1e435384a09d9e58903ce61edb26afaab3e589c3231597e9c014beac1f77c5bb`). Raw source text files totaled 137,199,293 bytes. No audio corpus and no 37.7 GB/31 GB audio subset was downloaded.

## 7.3 Cleaning and grouping

Text is normalized to Unicode NFC, trimmed, and whitespace-collapsed without stripping Indic characters. Empty/invalid content, NUL and replacement-character cases are rejected. Exact normalized case-insensitive duplicates are removed. A group identifier based on normalized-text hashing ties exact text variants/pairs together for splitting; source-linked pair records are grouped so related paired sentences do not cross partitions. Evaluation audit reports no group overlap and no exact duplicate group leakage. A character n-gram similarity audit found no cross-split pair above the audited 0.90 threshold. This is not a source-corpus-held-out evaluation: examples from the same source corpora occur in different partitions, so broader source/domain generalization remains a limitation.

## 7.4 Reproducibility manifest

The manifest records source/license, language and category counts, real/public-domain/synthetic counts, component and merged file sizes, hashes, split sizes and group split method. For the primary 5,000-row set, splits are 3,000 train, 1,000 validation and 1,000 test; model fitting after selection uses train plus validation, with test reserved for final evaluation. The separate OOD set is documented independently and is not folded into training.

---

# Chapter 8 — Custom language-identification methodology

## 8.1 Task formulation

The model assigns one sentence-level label from `en`, `hi`, `ta`, `or`, or returns an unknown/rejected result. It does not identify each token’s language in a mixed sentence. Code-mixed sentences receive the dominant language label according to their source annotation. A separate script classifier checks whether the observed Unicode script is consistent with a supported language path, helping prevent unsupported-script input from receiving a confident supported-language label.

## 8.2 Preprocessing and features

1. Validate the incoming request and length bounds.
2. Normalize text using Unicode NFC and whitespace normalization.
3. Classify script and reject unsupported script conditions.
4. Transform text using character TF–IDF with `analyzer="char"`, 2–5 character n-grams, `min_df=1`, and sublinear term frequency.
5. Score the four language classes.
6. Apply confidence and top-two margin rejection thresholds.
7. Return language/candidate/score/score-kind/script/reason metadata.

Short input below the implemented minimum of two code points is rejected. This is a model-validity guard, not a claim that every longer short sentence can be identified correctly.

## 8.3 Candidate models

- **Logistic Regression:** TF–IDF plus `LogisticRegression(max_iter=2000, class_weight="balanced")`.
- **Linear SVM:** TF–IDF plus `LinearSVC(class_weight="balanced", random_state=seed)`.

The vectorizer and classifier are serialized together as the production artifact. The checked-in artifact is `ml-service/artifacts/real-source-run/best_model.joblib`; its verified SHA-256 is `2a7f9b1e370d7ef3bea013c305f7e789d3fd711a619fcc3b87aa56cdd153126a` (17,701,793 bytes). The model is loaded from `MODEL_PATH` at FastAPI startup; `/health` includes `model_loaded`.

## 8.4 Confidence and unknown handling

For the selected LinearSVC model, the raw decision scores are not posterior probabilities. The service reports a normalized decision-score proxy and candidate margin. If the score/margin or script checks do not satisfy the recorded thresholds, output is rejected as unknown/ambiguous. Current calibrated values documented by the audit are minimum confidence `0.4401612939540062` and minimum margin `0.3342549208649863`. These are empirically selected thresholds, not guarantees of calibrated probability. Changing thresholds requires a new documented calibration/evaluation.

## 8.5 Training and split procedure

The experiment uses `StratifiedGroupKFold` with five outer folds (seed 42) to reserve the test set and four inner folds (seed 43) to select on validation. Recorded primary split sizes: train/validation/test = 3,000/1,000/1,000; model fitting after selection uses 2,100/700/700 train/validation rows in the recorded inner split. The workflow keeps groups intact and inspects leakage. The metrics below come from committed evaluation artifacts; the test set is the final held-out partition in that process.

---

# Chapter 9 — Experiments and results

## 9.1 Metrics

For `N` test examples, accuracy is the fraction with a correct class. For each class, precision is `TP/(TP+FP)`, recall is `TP/(TP+FN)`, and F1 is `2 × precision × recall / (precision + recall)`. Macro F1 is the unweighted arithmetic mean of the four per-language F1 scores, so each language contributes equally regardless of count. The confusion matrix rows are actual classes and columns are predicted classes in the order English, Hindi, Odia, Tamil. Latency is measured by the experiment harness and does not include browser, network, cold-start or provider translation latency.

## 9.2 Logistic Regression versus Linear SVM

| Metric | TF–IDF + Logistic Regression | TF–IDF + Linear SVM |
|---|---:|---:|
| Test accuracy | 0.9630 (96.30%) | **0.9690 (96.90%)** |
| Macro F1 | 0.960954 (0.9610) | **0.967575 (0.9676)** |
| English F1 | 0.919192 | **0.933002** |
| Hindi F1 | 0.947020 | **0.954774** |
| Odia F1 | 0.982630 | **0.987531** |
| Tamil F1 | 0.994975 | **0.994992** |
| Mean inference latency | 0.466 ms | 0.466 ms |
| P95 inference latency | 0.645 ms | 0.647 ms |

Linear SVM was selected because its validation macro F1 was 0.966572 versus 0.960168 for Logistic Regression. The reported test values are from the saved experiment artifact; they are not claims about a newly rerun experiment in this report generation step.

## 9.3 Confusion matrices

**Logistic Regression (actual rows / predicted columns: en, hi, or, ta)**

| Actual \ Predicted | en | hi | or | ta |
|---|---:|---:|---:|---:|
| en | 182 | 17 | 1 | 0 |
| hi | 11 | 286 | 3 | 0 |
| or | 1 | 1 | 198 | 0 |
| ta | 2 | 0 | 1 | 297 |

**Linear SVM (actual rows / predicted columns: en, hi, or, ta)**

| Actual \ Predicted | en | hi | or | ta |
|---|---:|---:|---:|---:|
| en | 188 | 11 | 1 | 0 |
| hi | 12 | 285 | 2 | 1 |
| or | 1 | 1 | 198 | 0 |
| ta | 2 | 0 | 0 | 298 |

## 9.4 Category performance for selected model

| Test category | Rows | Accuracy | Macro F1 |
|---|---:|---:|---:|
| Native script / English Latin | 400 | 1.0000 | 1.0000 |
| Romanized Indic | 300 | 0.9800 | 0.9849 |
| Genuine code-mixed | 300 | 0.9167 | 0.9198 |

Code-mixed results include dominant-label prediction, not per-token language tags. The category does not contain Odia code-mixed data because the verified row count is zero. An additional recorded check correctly predicted 88/100 English-dominant Hinglish, 88/100 Hindi-dominant Hinglish, and 99/100 Tamil-English examples in the cited audit set; these small task-specific checks should not be conflated with the 1,000-row held-out test.

## 9.5 Unknown-language evaluation

A separate set of 800 romanized samples from eight other Indic languages (100 each: Bengali, Gujarati, Kannada, Malayalam, Marathi, Punjabi, Sindhi and Telugu) was derived from the available Dakshina material and kept out of known-language training. It was divided by hash into 400 calibration examples and 400 untouched holdout examples. The previous lower confidence setting accepted 383/800 OOD examples (47.875%). After threshold calibration (`min_confidence=0.4401612939540062`, `min_margin=0.3342549208649863`), the untouched OOD holdout falsely accepted 82/400 (20.5%) and rejected 318/400 (79.5%). On known examples, accepted coverage was about 93%, with 98.92% accuracy among accepted examples, according to the audit. This demonstrates a trade-off: stricter rejection improves unknown rejection but discards some valid supported-language inputs. OOD data from the same broad source family is not a fully independent domain shift test.

## 9.6 Short-text candidate experiment

A separate, unpromoted short-text candidate used character-boundary features and Tatoeba examples. Although its reported short-set accuracy improved relative to the baseline (0.991935 versus 0.963710), its unknown false-acceptance result was worse (0.2525 versus 0.205) and the candidate slightly reduced primary held-out macro F1. It was not promoted. The production model artifact and audited thresholds remain unchanged by that experiment.

## 9.7 Interpretation

The 96.9% accuracy and 0.9676 macro F1 characterize a labeled language-identification test set with the recorded source mix and split process. They do not establish translation quality, speech-recognition accuracy, device voice quality, fairness across all dialects, or production availability. Native-script category performance is higher than code-mixed performance, and unknown-language rejection remains imperfect.

---

# Chapter 10 — Backend, API and provider integration

## 10.1 REST endpoints

The table summarizes current route implementation in `backend/src/routes/` and `backend/src/app.ts`; request details should be checked against `docs/api.md` before changing clients.

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/health` | Public | Express liveness response. Current handler returns static service status; it is not proof of database or ML readiness. |
| POST | `/api/auth/signup` | Public, rate-limited | Create account with validated email/password. |
| POST | `/api/auth/login` | Public, rate-limited | Authenticate and set session cookie. |
| GET | `/api/auth/me` | Authenticated | Return current user identity. |
| POST | `/api/auth/logout` | Authenticated/session cookie | Clear session cookie. |
| GET | `/api/ml/status` | Public, rate-limited | Report ML warm-up state (`starting`, `ready`, `unavailable`). |
| POST | `/api/detect` | Authenticated | Validate text and return custom model result. |
| POST | `/api/transcribe` | Authenticated | Accept audio multipart, call Whisper, then custom detection. |
| POST | `/api/translate` | Authenticated | Re-detect source, validate target, call Groq chat translation. |

## 10.2 Provider boundaries

The Express service owns API secrets and calls the Groq SDK. The browser never receives `GROQ_API_KEY`. FastAPI serves model inference and health; it does not translate. The backend translates only after custom detection and target validation. API responses carry structured result fields and actionable errors, while provider exceptions should be mapped to non-secret client-safe messages.

## 10.3 Translation behavior

The configured translation system prompt instructs the model to preserve meaning, context, tone and idiomatic intent; it requests fluent grammatically natural target language, preserves names/numbers/appropriate technical terms, handles idioms by meaning, and returns only the translation. Hindi output is specifically requested in Devanagari without unnecessary phonetic transliteration of unusual English words. Temperature is 0. This prompt shapes model behavior but does not constitute a formal translation-quality evaluation.

## 10.4 Error handling

The API validates input sizes and supported language codes, distinguishes unknown detection from provider failures, constrains uploaded audio and has a separate ML status endpoint. A successful provider HTTP response still requires semantic review for translation correctness. Provider quotas, network outages and cold-start delays can affect user requests.

---

# Chapter 11 — Authentication, privacy and data management

## 11.1 Account security

The backend validates signup data, normalizes email and hashes passwords with bcryptjs at cost factor 12. It signs an HS256 JWT with a configured secret, seven-day expiry and an HTTP-only `voice_session` cookie. Production cookies are Secure and SameSite=None; local development uses a development-appropriate SameSite setting. Logout clears the cookie. Because sessions are stateless, clearing a browser cookie does not revoke a copied, unexpired JWT at the server; token revocation is a future security improvement.

## 11.2 Database model and migration state

The active Prisma schema contains a `User` model with id, unique email, password hash and creation time. The initial migration historically created a `TranslationHistory` table; a later migration contains `DROP TABLE IF EXISTS "TranslationHistory"`. The current app has no active translation-history route, model or write path. This report does not apply or verify any production migration. Before applying the removal migration to an existing database, inspect its status, take a verified backup and confirm that any legacy history may be discarded; never reset the database as a shortcut.

## 11.3 Transcript and translation retention

Audio is held in backend memory for the request and forwarded for transcription. The active application does not write transcripts or translated text to PostgreSQL. The translation API returns results for the current interaction without saving history. External provider processing is still involved: users should be informed through the privacy notice about audio/text sent to Groq and the provider’s applicable retention terms.

## 11.4 Data-flow summary

```mermaid
erDiagram
  USER {
    string id PK
    string email UK
    string passwordHash
    datetime createdAt
  }
```

**Figure 11.1.** Active database entity model. There is no active translation-history entity in the current Prisma schema.

---

# Chapter 12 — Security and reliability

## 12.1 Implemented controls observed in source

- Helmet security headers are enabled in the Express application.
- CORS is configured around explicitly allowed origins with credential support; wildcard credentialed origin is not used.
- Authentication endpoints use rate limiting; the ML status endpoint also has a limiter. The inspected translation/detection routes do not show a separate explicit route rate limiter.
- Signup uses bcrypt password hashing; session cookie is HTTP-only and production-secure.
- JWT expiry is seven days; secrets are environment-configured.
- API payloads are validated with schemas and bounded JSON size (64 KiB).
- Audio upload is memory-backed, restricted to WebM/Ogg media types and bounded by configured size (default 10 MiB).
- Provider API keys remain server-side.
- FastAPI prediction input is constrained; model availability is reported through health state.
- Frontend ML polling is bounded, visibility-aware, avoids overlapping requests, and cleans up on component unmount.

## 12.2 Risks and operational safeguards

1. **Stateless logout:** a copied JWT remains valid until expiry. Consider short-lived access tokens plus revocation or refresh-token rotation if the threat model requires it.
2. **Translation route abuse:** add provider-cost-aware rate limits and request quotas before broad public usage.
3. **Provider data processing:** review contractual retention, regional processing and user disclosure; do not infer privacy guarantees from HTTPS alone.
4. **Upload validation:** MIME checks and size caps reduce exposure but do not prove file content safety. Maintain dependency updates and provider-side constraints.
5. **CORS and cookies:** keep exact production origin, HTTPS, Secure/HttpOnly and SameSite configuration aligned across domains.
6. **Cold starts:** ML warm-up reports state without sending dummy predictions; the UI retries with bounded backoff.
7. **Health checks:** current Express `/health` is liveness only. A separate readiness check should be explicit if deployment orchestration needs dependencies.
8. **Secrets:** provide only variable names in public docs; use deployment secret stores and rotate any credential that was ever committed or exposed.

## 12.3 Privacy by design

Not persisting translation contents reduces retained sensitive text, but requests are still transmitted to provider services. Audio is not stored in the application database; it is processed in memory and sent to Groq for transcription. The report does not assert provider-side deletion or zero retention.

---

# Chapter 13 — Deployment and operations

## 13.1 Owner-provided production URLs

| Service | Hosting | URL |
|---|---|---|
| Frontend | Vercel | https://vaani-translator.vercel.app |
| Express backend | Render | https://voice-backend-5u7a.onrender.com |
| FastAPI ML service | Render | https://voice-br27.onrender.com |

These URLs and hosting roles were supplied by the project owner. They are documented here as the intended/current deployment topology; direct live availability and complete end-to-end production behavior were not independently verified during preparation of this report. Render free-tier services may sleep or cold-start, with latency and availability subject to provider plan changes.

## 13.2 Configuration names

Use deployment secrets/environment configuration; do not place values in source control.

| Service | Variable names observed |
|---|---|
| Frontend | `VITE_API_URL` |
| Backend | `NODE_ENV`, `PORT`, `HOST`, `FRONTEND_ORIGIN`, `DATABASE_URL`, `COOKIE_SECRET`, `ML_SERVICE_URL`, `GROQ_API_KEY`, `GROQ_STT_MODEL`, `GROQ_TRANSLATION_MODEL`, `MAX_AUDIO_BYTES` |
| ML | `HOST`, `PORT`, `MODEL_PATH`, `MIN_CONFIDENCE`, `MIN_MARGIN` |
| Compose/root example | `APP_DOMAIN`, `POSTGRES_PASSWORD`, `COOKIE_SECRET`, `GROQ_API_KEY`, `GROQ_STT_MODEL`, `GROQ_TRANSLATION_MODEL` |

`HF_TOKEN` is relevant only to optional gated-source retrieval procedures; it is not needed for serving the checked-in model artifact. Variable values are intentionally omitted.

## 13.3 Build and launch

The repository includes Vite frontend commands, TypeScript/Express backend scripts, FastAPI Python service configuration and Docker/Compose/Caddy deployment assets. For local setup, follow root `README.md`, `backend/README.md`, `ml-service/README.md` and `docs/deployment.md`; install dependencies using the checked-in lockfiles, supply local `.env` values and download/verify the model artifact only if it is not present. Production migrations should be reviewed/backed up and executed as an explicit operator action, not part of service startup.

## 13.4 Model artifact integrity

The production artifact is approximately 17.7 MB and checked into the repository at the audited snapshot. Its SHA-256 is `2a7f9b1e370d7ef3bea013c305f7e789d3fd711a619fcc3b87aa56cdd153126a`. Deployment should verify this hash before serving. If retrieving externally, follow the repository README’s documented artifact retrieval procedure and do not substitute the short-text candidate or retrain without recording a new experiment.

---

# Chapter 14 — Testing and verification

## 14.1 Test strategy

Testing is split across frontend component/library tests, backend unit/integration tests, ML service tests and manual provider/browser checks. Automated mocks validate request structure and error handling but do not establish actual provider quality or physical-device behavior.

## 14.2 Recorded automated results

| Layer | Recorded result | Verification class / qualification |
|---|---|---|
| Backend | 36 tests passed; TypeScript production build passed in the latest local check recorded in this project thread | Automated local; does not prove hosted service state. |
| Frontend | 23 tests passed; TypeScript check and Vite production build passed in latest local check | Automated local; does not prove microphone hardware or all viewport behavior. |
| ML service | 38 tests passed in the integration report dated 11 November 2026; Python compile and dependency check passed | Automated local; model-load tests included; not a new run during report generation. |
| Model evaluation | Saved artifacts report LR and SVM test metrics, category metrics and latency | Reproducible experiment records; report numbers transcribed, not retrained for this document. |
| Provider integration | Prior integration report recorded successful live Groq translation checks for English/Hindi/Tamil/Odia and a Whisper smoke call | Historical live-provider check; depends on credentials/model availability and was not repeated for this report. |
| Browser speech | Web Speech API implementation supports locale matching and missing-voice errors | Device-dependent; not manually validated on every target browser/voice. |
| Microphone | Browser MediaRecorder path and automated tests exist | Actual microphone sessions are not asserted here as newly tested. |
| Production services | Public URLs supplied by owner | Not independently verified during report generation. |

The backend/frontend test counts above are from the recent prior local verification in this project session; the ML test count is from `docs/integration-report.md`. The report-generation step itself validates report artifacts only and does not modify or rerun application tests.

## 14.3 Recommended release acceptance tests

Before a public academic demonstration, run signup/login/logout with a clearly disposable account; test protected endpoints and cookie flags; run `/health` and ML `/health`; test Hindi/English/Tamil/Odia detection plus unknown input; test translations with qualified speakers; exercise recording on actual browsers; check target-language voice availability; review service logs without secrets; verify no translation content appears in database; and run a backup/restore rehearsal before any schema migration.

---

# Chapter 15 — Limitations and ethical considerations

## 15.1 Dataset coverage

The 5,000-row dataset has no verified Odia code-mixed examples, and English romanization is not applicable. Romanized text varies in spelling and dialect. Source-domain overlap across splits means the reported holdout is not a fully source-independent benchmark. The OOD rejection evaluation uses other languages from the same broad Dakshina source family and still falsely accepts a portion of unknown inputs.

## 15.2 Model limitations

The classifier produces a sentence-level dominant language label, not token-level language identification. Short strings, names, numbers, quotations, transliteration variants and code-mixed balance can produce ambiguity. Its SVM score proxy should not be interpreted as probability. Confidence thresholds encode a coverage/rejection trade-off and require monitoring if the input distribution changes.

## 15.3 Provider dependence and quality

Whisper and chat translation are third-party services. Latency, supported language quality, model identifiers, usage limits, pricing and retention conditions can change. Translation is not clinically or legally certified. Human review is recommended for consequential content. Odia transcription is not verified; a locale voice may not be available for Odia or any language on a particular browser.

## 15.4 Privacy and user expectations

Users should understand that speech audio is transmitted to the backend and an external transcription provider, and typed/transcribed text is transmitted to translation and language-identification services. Although Vaani does not save translation history in PostgreSQL, external providers may process data under their own terms. Do not enter sensitive personal, legal, medical or financial information without an appropriate privacy review.

## 15.5 Fairness and responsible use

Performance may vary by dialect, region, spelling convention, age, microphone, noise and code-mixing style. A rejection outcome is preferable to a fabricated certainty, but users should be allowed to edit transcription and retry with a fuller sentence. The tool is assistive and should not replace qualified interpretation for high-stakes communication.

---

# Chapter 16 — Conclusion and future work

## 16.1 Conclusion

Vaani demonstrates an integrated four-language voice and text translation application with a custom source-language classifier and externally provided speech and translation services. The custom character-TF–IDF Linear SVM outperformed the Logistic Regression baseline on the recorded validation selection and held-out test results. The project documents actual data counts and licenses, rejects uncertain inputs, and keeps transcripts/translations out of the active PostgreSQL schema and write path. It also identifies important boundaries: the classifier is not a translator, provider capabilities are external, Odia mixed data is unavailable, unknown rejection is imperfect, and hosted service availability must be checked independently.

## 16.2 Future work

1. Collect properly licensed, independently reviewed Odia-English code-mixed data; retain annotator provenance and do not synthesize it as real speech/text.
2. Add source-corpus-held-out and time-based validation, dialect-stratified testing, calibration plots and ongoing drift checks.
3. Improve short-text rejection or abstention using independently sourced data without weakening validation.
4. Evaluate translation with bilingual human review and task-specific measures; report provider model/version and sampling date.
5. Verify Whisper performance for Odia with a licensed, representative speech set before advertising support.
6. Add provider-cost-aware rate limits, abuse monitoring, and explicit privacy disclosures.
7. Consider revocable sessions and token rotation while preserving secure cookie protections.
8. Add monitored readiness checks, structured redacted observability and deployment rollback procedures.
9. Perform manual accessibility, mobile-device and browser voice inventory testing.
10. Revisit data retention and provider terms periodically; keep the no-history privacy decision explicit.

---

# Chapter 17 — References

All web resources below were accessed or inspected for report preparation on 17 November 2026. Provider documentation and hosting terms can change.

1. Radford, A. et al. “Robust Speech Recognition via Large-Scale Weak Supervision.” 2022. [arXiv:2212.04356](https://arxiv.org/abs/2212.04356).
2. AI4Bharat. “Bhasha-Abhijnaanam: A Dataset for Indic Language Identification.” ACL 2023. [ACL Anthology paper](https://aclanthology.org/2023.acl-short.71/); [dataset card](https://huggingface.co/datasets/ai4bharat/Bhasha-Abhijnaanam).
3. Google Research. “Dakshina: A Multilingual Dataset for Transliteration.” [Dataset repository](https://github.com/google-research-datasets/dakshina).
4. LINGO Lab, IIT Gandhinagar. “COMI-LINGUA: Code-Mixed Language Identification and Analysis.” [Repository](https://github.com/lingo-iitgn/COMI-LINGUA); [project page](https://lingo.iitgn.ac.in/codemixing/).
5. Hande, A. et al. “Offensive Language Identification in Dravidian Languages.” [Dataset card](https://huggingface.co/datasets/community-datasets/offenseval_dravidian); [paper](https://arxiv.org/abs/2106.09460).
6. Project Gutenberg. *The Adventures of Sherlock Holmes*, eBook 1661. [Book record](https://www.gutenberg.org/ebooks/1661); [license and terms](https://www.gutenberg.org/policy/license.html).
7. Government of India, Copyright Office. Copyright Act, 1957, Section 22. [Official text](https://copyright.gov.in/Copyright_Act_1957/chapter_v.html).
8. scikit-learn developers. `TfidfVectorizer`. [API reference](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html).
9. scikit-learn developers. `LinearSVC`. [API reference](https://scikit-learn.org/stable/modules/generated/sklearn.svm.LinearSVC.html).
10. scikit-learn developers. `StratifiedGroupKFold`. [API reference](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.StratifiedGroupKFold.html).
11. scikit-learn developers. Model evaluation and scoring. [User guide](https://scikit-learn.org/stable/modules/model_evaluation.html).
12. Groq. Speech-to-text API documentation. [Documentation](https://console.groq.com/docs/speech-to-text).
13. Groq. Chat completions and models. [Chat API](https://console.groq.com/docs/text-chat); [model catalog](https://console.groq.com/docs/models).
14. Meta. React documentation. [React Learn](https://react.dev/learn).
15. Vite team. Vite guide. [Documentation](https://vite.dev/guide/).
16. Tailwind Labs. Tailwind CSS v3 documentation. [Documentation](https://v3.tailwindcss.com/docs).
17. OpenJS Foundation. Express routing guide. [Documentation](https://expressjs.com/en/guide/routing/).
18. FastAPI. FastAPI documentation. [Documentation](https://fastapi.tiangolo.com/).
19. Prisma. Prisma ORM documentation, v6. [Documentation](https://www.prisma.io/docs/v6/orm).
20. PostgreSQL Global Development Group. PostgreSQL documentation. [Documentation](https://www.postgresql.org/docs/current/).
21. MDN Web Docs. Web Speech API. [Documentation](https://developer.mozilla.org/en-US/docs/Web/API/Web_Speech_API); [SpeechSynthesis](https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesis).
22. Vaani repository. Source code, dataset manifests, model artifacts, experiment results and project documentation. [Public GitHub repository](https://github.com/Khubaib-programmer/voice).

---

# Chapter 18 — Appendices

## Appendix A — Repository structure

```text
voice/
├── frontend/                 React + TypeScript + Vite client
│   ├── public/               Brand and browser icons
│   ├── src/                  App, components, API and browser features
│   └── tests/                Frontend tests
├── backend/                  Express + TypeScript REST API
│   ├── prisma/                Schema and migration history
│   ├── src/                   Routes, providers, auth, config
│   └── tests/                 Backend tests
├── ml-service/               FastAPI custom language identifier
│   ├── artifacts/             Model, manifests and evaluation outputs
│   ├── src/indic_id/          API, data, scripts, model and experiments
│   └── tests/                 ML tests
├── docs/                     Architecture, datasets, evaluation, API, deployment
├── docker-compose.yml        Local/production-oriented service composition
├── Caddyfile                 HTTPS reverse-proxy configuration
└── README.md                 Project and setup overview
```

## Appendix B — Artifact and reproducibility record

| Item | Recorded value |
|---|---|
| Selected model | Linear SVM with character TF–IDF pipeline |
| Artifact path | `ml-service/artifacts/real-source-run/best_model.joblib` |
| Artifact size | 17,701,793 bytes |
| SHA-256 | `2a7f9b1e370d7ef3bea013c305f7e789d3fd711a619fcc3b87aa56cdd153126a` |
| Primary dataset rows | 5,000 unique real-source records |
| Split sizes | 3,000 train / 1,000 validation / 1,000 test |
| Synthetic augmentation | 0 rows |
| Odia code-mixed examples | 0 verified rows |
| Saved SVM test accuracy | 0.9690 |
| Saved SVM test macro F1 | 0.9675747939 |

To verify the artifact locally, from repository root run:

```bash
shasum -a 256 ml-service/artifacts/real-source-run/best_model.joblib
```

The output must match the SHA-256 above. Do not substitute the separate short-text candidate artifact for the deployed model.

## Appendix C — Sample API shapes

The following are schematic shapes based on the active API contract; exact optional fields and validation messages should be confirmed in `docs/api.md` and route schemas.

```json
{
  "language": "en",
  "candidate_language": "en",
  "confidence": 0.5308,
  "confidence_kind": "normalized_decision_score_proxy",
  "script": "Latin",
  "reason": null
}
```

A score such as `0.5308` is a model decision score proxy, not a probability. Unknown results may omit an accepted `language` while retaining candidate and rejection metadata.

## Appendix D — Environment variable names

Only names are listed here. Supply values through local untracked environment files or the hosting provider’s secret manager.

```text
Frontend: VITE_API_URL
Backend: NODE_ENV, PORT, HOST, FRONTEND_ORIGIN, DATABASE_URL, COOKIE_SECRET,
         ML_SERVICE_URL, GROQ_API_KEY, GROQ_STT_MODEL,
         GROQ_TRANSLATION_MODEL, MAX_AUDIO_BYTES
ML service: HOST, PORT, MODEL_PATH, MIN_CONFIDENCE, MIN_MARGIN
Compose/root examples: APP_DOMAIN, POSTGRES_PASSWORD, COOKIE_SECRET,
                       GROQ_API_KEY, GROQ_STT_MODEL, GROQ_TRANSLATION_MODEL
```

## Appendix E — Glossary

| Term | Meaning |
|---|---|
| Character n-gram | Contiguous sequence of n characters used as a feature. |
| TF–IDF | Term frequency–inverse document frequency feature weighting. |
| Macro F1 | Mean of per-class F1 values, weighting every class equally. |
| Code-mixed | Text combining two languages within one sentence or utterance. |
| Romanized | Indic language represented using Latin characters rather than its usual script. |
| OOD | Out-of-distribution input not belonging to the supported language classes. |
| Abstention / rejection | Model declines to assign an accepted supported-language result. |
| Decision-score proxy | Normalized classifier score used for thresholding; not a probability. |
| Cold start | Delay while an idle hosted service starts before responding. |

## Appendix F — Scope and verification checklist

- [x] Four-language scope stated consistently: Hindi, English, Tamil and Odia.
- [x] English romanized marked N/A.
- [x] Odia code-mixed data gap reported rather than filled synthetically.
- [x] Third-party Whisper, Groq translation and browser TTS distinguished from custom ML.
- [x] Model metrics transcribed from saved artifacts and identified as language-ID metrics.
- [x] No production secrets or environment values included.
- [x] No claim of verified Odia speech recognition or universal browser voice availability.
- [x] Translation-history status described from active schema and code, with migration caution.
- [x] Public deployment URLs qualified as owner-provided and not independently live-verified here.
