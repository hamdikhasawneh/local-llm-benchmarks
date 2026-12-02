"""Exercise the real isolated Gradio queue on an unused loopback port."""
import json
import socket
import time
from importlib import import_module

from app import build_ui
from environment import ROOT
from pipeline import Pipeline
from routing import message_text

Client = import_module("gradio_client").Client
TURNS = (
    ("direct", "What is the maximum stated operating speed for BMW Traffic Jam Assistant?"),
    ("explanation", "What can Toyota Traffic Jam Assist do and what remains my responsibility?"),
    ("comparison", "How do I apply the electric parking brake in the Bronco and Mustang Mach-E?"),
    ("topic", "What happens when I brake while Toyota Traffic Jam Assist is operating?"),
    ("follow_up", "What about the steering wheel?"),
    ("unsupported", "How much does Ford charge for a replacement Bronco parking brake switch?"),
)


def main():
    ui = build_ui(Pipeline())
    ui.queue(max_size=8, default_concurrency_limit=1)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    ui.launch(server_name="127.0.0.1", server_port=port, prevent_thread_lock=True,
              share=False, inbrowser=False, enable_monitoring=False)
    try:
        client = Client(f"http://127.0.0.1:{port}", verbose=False)
        dependencies = ui.config["dependencies"]
        submit = next(d for d in dependencies if d["api_name"] == "respond")
        reset = next(d for d in dependencies if d["api_name"] == "reset")
        history = []
        destination = ROOT / "results" / f"queue-smoke-{time.time_ns()}.jsonl"
        with destination.open("x", encoding="utf-8") as output:
            for kind, question in TURNS:
                history = client.submit(question, history, fn_index=submit["id"]).result(timeout=150)[1]
                answer = message_text(history[-1]["content"])
                if history[-1]["role"] != "assistant" or "Processing time:" not in answer:
                    raise RuntimeError(f"Incomplete UI response for {kind}")
                output.write(json.dumps({"kind": kind, "question": question, "answer": answer}) + "\n")
                output.flush()
                print(kind, flush=True)
            history = client.predict(fn_index=reset["id"])[1]
            if history:
                raise RuntimeError("Reset did not clear the chat")
            output.write(json.dumps({"reset_cleared_history": True}) + "\n")
    finally:
        ui.close()


if __name__ == "__main__":
    main()
