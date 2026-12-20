# Saathi

Saathi helps a family member configure medicine reminders for an older parent. At each fired dose, the elder sees a spoken reminder and taps **Taken**. If confirmation does not arrive, the family receives an SNS alert.

Saathi only sends reminders and reports confirmation status. It does not give medical advice or change doses. This statement is also shown in both user pages.

## Architecture
```mermaid
flowchart LR
 Family --> API[API Gateway + Lambda] --> DDB[(DynamoDB Patients/Doses/DoseEvents)]
 API --> Polly --> S3[(S3 audio)]
 Scheduler[EventBridge Scheduler] --> API
 API --> SNS[SNS family alert]
 Elder[Static S3 page] --> API
```

AWS services are represented in `template.yaml`. DynamoDB stores three tables, Lambda and HTTP API expose the endpoints, EventBridge Scheduler is the intended one-time reminder/escalation trigger, Polly creates audio, S3 stores static files/audio, and SNS delivers escalation notifications. The current Python handler contains the shared state-machine logic. AWS adapters for persistence, Polly, S3 presigning, and Scheduler wiring still need to be connected before production deployment.

## Local mock mode
```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
MOCK_AWS=1 ESCALATION_MINUTES=1 REPEAT_MINUTES=1 python dev_server.py
```
Serve `frontend/` with `python -m http.server 8080 --directory frontend`, create a patient and dose in `family.html`, then use **Fire reminder now**. Open `elder.html?patient=ID` to confirm. The mock uses in-memory dictionaries, browser speech synthesis fallback, and prints SNS-style escalation messages. It does not call AWS.

## Deploy
```bash
sam build
sam deploy --guided
```
Set `ESCALATION_MINUTES`, `REPEAT_MINUTES`, and `SNS_TOPIC_ARN` in the deployed environment. Add an SNS email subscription and confirm it. Real AWS credentials and wiring are required. The SAM template provisions the AWS resources but this repository has not been deployed to AWS here.

## API
POST `/patients`, POST/GET `/patients/{id}/doses`, POST `/patients/{id}/doses/{doseId}/fire`, GET `/patients/{id}/pending`, POST `/events/{eventId}/confirm`, and GET `/patients/{id}/dashboard`.

## Tests and limitations
Run `pytest`. Tests cover confirmation idempotency, escalation state transitions, and English/Hindi/Tamil templates. Browser integration, Polly voice availability, S3 hosting, EventBridge scheduling, DynamoDB conditional writes, API Gateway, SNS delivery, and AWS IAM have not been tested with live AWS credentials. Tamil is configured for browser TTS because Polly voice availability varies by region. A TODO remains to map available regional Polly voices.

## AI tools used
Built with OpenAI Codex and Claude for planning and implementation.
