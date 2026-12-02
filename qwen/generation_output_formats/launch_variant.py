"""Launch an experimental output contract with the inherited Gradio interface."""
import argparse

from app import PREMIUM_CSS, build_ui
from pipeline import Pipeline


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", choices=("A", "B", "C"), default="A")
    parser.add_argument("--port", type=int, default=7871)
    args = parser.parse_args()
    pipeline = Pipeline()
    pipeline.generation_config = {"mode": args.config}
    ui = build_ui(pipeline)
    ui.queue(max_size=8, default_concurrency_limit=1)
    ui.launch(server_name="127.0.0.1", server_port=args.port, share=False,
              inbrowser=False, enable_monitoring=False, css=PREMIUM_CSS)


if __name__ == "__main__":
    main()
