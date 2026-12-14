import os
import uvicorn

PORT = int(os.environ.get("AGENT_VOICE_PORT","18765"))

def main() -> None:
    uvicorn.run("agent_voice.tts_web:app", host="127.0.0.1", port=PORT)

if __name__ == "__main__":
    main()
