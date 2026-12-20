# Field voice desk

A phone field desk on Twilio Conversation Relay. The caller names a demo lot and what they saw. The desk reads the lot back, checks the weather, writes the note, and confirms it aloud. The caller can talk over the reply. Playback stops, and the next finished turn is the one that gets an answer.

This is a Conversation Relay session. It is not a spoken menu that waits for a key or a recording.

## What a call does

1. Twilio fetches `POST /voice` and gets `<Connect><ConversationRelay>`.
2. The welcome line asks for a demo lot and what the caller saw.
3. Partial transcripts (`last: false`) are ignored.
4. A finished turn (`last: true`) is handled by the field desk.
5. The reply is streamed as text tokens with `interruptible` and `preemptible` set.
6. An `interrupt` event stops any tokens that have not been sent yet.
7. `POST /voice/action` hangs up when Conversation Relay returns the call.

Demo lots are North demo, South demo, and East demo. They are labels for this exercise. Weather is the National Weather Service forecast at the published field pin 43.31858, -89.07277. Notes stay in process memory for that call, including a reconnect with the same call SID.

## Run locally

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
.venv/bin/uvicorn field_voice.app:app --host 127.0.0.1 --port 8080
```

`FIELD_VOICE_DEV=1` accepts unsigned Twilio requests so a local socket can be exercised. Set `FIELD_VOICE_DEV=0` and `TWILIO_AUTH_TOKEN` before a public hostname. The token is read from the environment and is not stored in this repo.

`FIELD_VOICE_MODEL=desk` speaks the desk sentence. `auto` does the same unless `XAI_API_KEY` is set, in which case `grok-4.7` at `https://api.grok.com/v1` phrases those same facts. A failed model call speaks the desk sentence. The model is not given a way to invent the lot, the note, or the forecast.

## Tests

```bash
.venv/bin/pytest
```

The tests do not call Twilio or the weather service. They use a canned forecast.

## Live line

The desk is on `https://tri-countyhempresources.com/field-voice/voice`. Two voice numbers currently point there: (608) 573-8123 in Poynette, and (920) 881-6970. Neither number is on the customer-care text campaign. The grower line stays on its own webhook.

## Contest wiring

This repository is the agent. It does not replace an existing production voice webhook.

- Buy or assign a second Twilio number for judges. This project does not buy one.
- Point that number's voice webhook at `POST https://YOUR_HOST/voice` on a public `wss` host.
- Leave any existing business number on its current webhook.
- Conversation Relay is not available on a Twilio trial account.
- A public git host needs this MIT license visible in the repository About field.
- A Devpost submission and a YouTube demo are separate steps. Do not upload them from this tree.

## Demo script

Call the contest number. After the welcome line, say: "North demo, standing water on the path." The desk should read North demo back, say that it wrote the note, and give the field forecast. Start talking while it is still speaking. Playback should stop. Then say: "Read that note back." The last line should include the standing-water note. Say "Goodbye" to end the session.
