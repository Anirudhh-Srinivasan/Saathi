# Saathi · Winter Hacks 2026

Families living apart can set up daily reminders, hear them in English, Hindi or Tamil, and see whether an older parent tapped **Taken**. An unconfirmed reminder repeats once before a family alert.

**Saathi only sends reminders. It does not give medical advice.** It reports button presses and never changes doses. A confirmation does not prove a medicine was taken.

Use fictional demo data only. This prototype has no authentication, uses wildcard CORS and has one SNS topic per stack. Every subscriber receives every patient's alerts and weekly reports. The form's family email is contact metadata. Only the stack parameter controls delivery. Anyone with API access can trigger billable calls.

## Run locally

Use Python 3.12. From this directory run

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
MOCK_AWS=1 ESCALATION_MINUTES=0.25 REPEAT_MINUTES=0.25 python dev_server.py
```

Open [the family page](http://localhost:5000/family.html), add a patient and bookmark the resulting URL. **Open elder page** opens a second tab. Keep it open for five-second polling. Use **Tap to hear** if autoplay is blocked. Available browser voices depend on the device.

Flask serves both pages and forwards API requests to the shared handler. In mock mode dictionaries reset on restart, timers run in-process, SNS prints to stdout, speech uses the browser, weather starts normal and reports use a template. The sample OCR and model output are fixed for every JPEG or PNG. Nothing goes to AWS or Open-Meteo. The two 0.25 values give a 15-second wait before each transition.

## Three-minute walkthrough

1. **0:00–0:25** Introduce the distance problem, create a fictional patient and open the elder tab.
2. **0:25–1:10** Upload a sample image, click **Read prescription**, show the printed lines, two times and the warning. Explain the mock fixture. Remove the unreadable row if you cannot verify it. Show the empty schedule, then **Confirm and save schedule**.
3. **1:10–1:50** Click **Simulate severe cold today**, show the simulated chip, fire a dose and hear the winter line. Tap **Taken** and show the updated family status.
4. **1:50–2:35** Fire a second reminder and leave it open. Show **REPEATED**, then **ESCALATED** and the mock SNS console line.
5. **2:35–3:00** Click **Generate digest now** and show 1 of 2 taken, 50%, one escalation and the time period. This assumes only two events fired.

## Architecture

```mermaid
flowchart LR
  UI[Family and elder pages] --> GW[HTTP API] --> L[Python Lambda]
  L --> D[(DynamoDB Patients, Doses, DoseEvents)]
  L --> S[EventBridge Scheduler] --> L
  R[Daily and weekly EventBridge rules] --> L
  L --> P[Polly] --> B[Private S3]
  L --> B
  B --> T[Textract] --> M[Bedrock Converse]
  L --> M
  L --> W[Open-Meteo]
  L --> N[SNS email]
```

One Lambda handles HTTP and scheduled payloads. The optional public S3 website contains only static files. Private S3 holds uploads under `prescriptions/` and Polly MP3s under `audio/`, with a two-day expiration rule. Audio links expire after 15 minutes. Tamil and Polly failures use browser speech.

All dates and times use Asia/Kolkata. Saving a dose schedules its next occurrence. Each scheduled fire creates the next day's one-time schedule. Demo fires leave the daily schedule unchanged. Separate checks move PENDING to REPEATED then ESCALATED. Conditional writes allow confirmation from either active state and preserve the original timestamp on retries.

## HTTP API

All bodies are JSON. In the table, P means `/patients/{id}`.

| Method and path | Behavior |
|---|---|
| POST /patients | name, language (en/hi/ta), family_name, family_email, city, lat, lon. Defaults to Chennai at 13.0827, 80.2707. Set coordinates yourself for another city. |
| POST / GET P/doses | Create or list daily reminders. Send drug, dose, time (HH:MM), with_food (before/after/none). |
| POST P/doses/{doseId}/fire | Fire a demo event immediately. |
| GET P/pending | Oldest active event with speech fields, or an empty object. |
| POST /events/{eventId}/confirm | Idempotent Taken action. |
| GET P/dashboard | Today's fired events. |
| POST P/prescription | Send `{"image":"<raw base64>"}` for a JPEG or PNG up to 4 MB. Returns draft, ocr and mock. |
| POST P/prescription/confirm | Send `{"items":[...]}` with the edited rows. Each time creates one daily dose. |
| GET P/weather | City, today's date and up to seven daily chips stored on the patient. |
| POST P/weather/simulate | Send `{"level":"SEVERE_COLD"}`. Also accepts COLD, NORMAL or FOG. Overrides today only and marks it simulated, including on AWS. |
| GET P/digest | Calculate and cache a new report without emailing it. |
| GET P/digest/latest | Read the last cached report, or an empty object. |

### Verify before saving

Textract DetectDocumentText supplies OCR lines to Bedrock Converse. The prompt requires literal values and null for uncertainty. The parser strips Markdown fences, checks row shape, times, food and confidence, and flags source lines absent from OCR. The UI highlights scores below 0.8 and missing fields. OCR and generated text can be wrong even with high confidence. Compare every field to the image. The read endpoint never writes doses. Confirmation validates all rows before writing. A sample edited item is

```json
{"drug":"Med A","dose":"demo label","times":["08:00","20:00"],"with_food":"after","confidence":0.95,"source_line":"Med A demo label 08:00 20:00 after"}
```

### Winter and weekly rules

Open-Meteo uses coordinates at creation and daily at 00:05 IST. The sample thresholds in backend/weather.py use minimum temperature at or below 5°C for SEVERE_COLD, up to 12°C for COLD, otherwise NORMAL. Any available hourly visibility below 1,000 m flags possible fog. These are demo thresholds. Unavailable forecasts show UNKNOWN. A cold or fog flag adds a localized comfort line to newly fired reminders.

Sunday at 20:00 IST the weekly job publishes one digest per patient to SNS. Python counts events fired today and the preceding six calendar days, including demo events and outstanding reminders. Adherence is TAKEN divided by all events, or zero with none. Only ESCALATED counts as missed. Scheduled hours group into morning (05–11), afternoon (12–16), evening (17–20) and night (remaining hours). Ties are listed. Bedrock receives aggregate counts and period labels for wording only. The numeric card comes from Python. Failed or rejected summaries use a template. Generated prose can still misstate facts.

## Deploy a demo stack

1. Install AWS CLI, SAM CLI and make. Configure AWS credentials. Use **us-east-1** throughout. In the [Bedrock model catalog](https://console.aws.amazon.com/bedrock/home?region=us-east-1#/model-catalog) open a Converse-compatible text model, try the playground and complete any provider requirements. Many models already have access enabled. See [model access](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html) and the [Nova Lite model ID](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-lite.html).
2. Run the following, replacing the email and selecting a model ID available to your account.

```bash
export AWS_DEFAULT_REGION=us-east-1
export BEDROCK_MODEL_ID=amazon.nova-lite-v1:0
export FAMILY_EMAIL=replace-me@example.com
sam validate --lint --region us-east-1
sam build
sam deploy --guided --stack-name saathi --region us-east-1 \
  --parameter-overrides "ModelId=$BEDROCK_MODEL_ID FamilyEmail=$FAMILY_EMAIL EscalationMinutes=1 RepeatMinutes=1 PublicWebsite=false"
```

3. Verify the guided parameters and review the public API and IAM changes. SAM uses the Makefile to package backend Python files and uses the runtime boto3. The template supplies BEDROCK_MODEL_ID, BEDROCK_REGION, ESCALATION_MINUTES, REPEAT_MINUTES, PATIENTS_TABLE, DOSES_TABLE, EVENTS_TABLE, BUCKET, SNS_TOPIC_ARN, TARGET_ARN and SCHEDULER_ROLE. Leave MOCK_AWS unset on Lambda. AWS delay parameters use whole minutes for the demo.
4. Click **Confirm subscription** in the SNS email sent to FamilyEmail. Check the subscription is confirmed in us-east-1.
5. Set API_BASE in frontend/api.js to the stack's ApiUrl without a trailing slash. Run `python -m http.server 8080 --directory frontend` and open http://localhost:8080/family.html. Restore the localhost:5000 base for mock mode.
6. For optional S3 website hosting set PublicWebsite=true during deployment only if public website policies are permitted. Run `aws s3 sync frontend/ s3://YOUR_WEBSITE_BUCKET/ --region us-east-1` using WebsiteBucket from stack outputs. Open WebsiteUrl. The S3 website uses HTTP. Keep the private bucket separate. No account-wide access changes are needed for the localhost option.

## Limits and verification

Local checks cover pytest, a headless Chromium mock walkthrough, SAM validation and build. No live AWS deployment or real service delivery was verified. Check regional voices, OCR accuracy, model output, forecast availability, email delivery, mobile camera behavior and scheduling latency before presenting. The implementation uses paginated table scans for small demos. Synchronous OCR or large schedules can hit HTTP timeouts. Multi-row saves, scheduling and notifications are separate operations. Partial failures or retries can leave missing schedules, duplicate events or undelivered alerts. Check the dashboard before resubmitting. One-time schedules created at runtime are outside CloudFormation. Remove remaining saathi- schedules for this stack and empty its buckets before deleting the stack.

## AI tools used

OpenAI Codex for implementation and testing. Claude for planning.
