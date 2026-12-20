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

`FIELD_VOICE_MODEL=desk` speaks the desk sentence. `auto` does the same unless `XAI_API_KEY` is set, in which case `grok-4.7` at `https://api.grok.com/v1` phrases those same facts. `grok` calls the model at low reasoning effort and falls back to the desk sentence if the call fails or takes longer than eight seconds. The model phrases the desk facts. It may also map a lot the phrase list missed, and only when the caller actually said north, south, or east. It cannot invent the lot, the note, or the forecast.

## Tests

```bash
.venv/bin/pytest
```

The tests do not call Twilio or the weather service. They use a canned forecast.

## Live line

The desk is on `https://tri-countyhempresources.com/field-voice/voice`. The contest number is (920) 881-6970. It is voice only. The grower line stays on its own webhook.

## Contest wiring

This repository is the agent. The phone number for judges is (920) 881-6970. It is voice only. The webhook is `POST https://tri-countyhempresources.com/field-voice/voice`. The business line stays on its own webhook and is not this project.

- Conversation Relay is not available on a Twilio trial account.
- This MIT license is the license for the repository.
- A Devpost submission and a YouTube demo are separate from this tree.

## Demo script

Call (920) 881-6970. After the welcome line, say: "North demo, standing water on the path." The desk should read North demo back, say that it wrote the note, and give the field forecast. Start talking while it is still speaking. Playback should stop. Then say: "Not the north demo. South demo, a fallen branch." The desk should save the branch on South demo. Say: "Read that note back." The last line should include the branch. Say "Goodbye" to end the session.
