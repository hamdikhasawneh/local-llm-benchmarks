"""Run exactly five frozen manual-evidence cases with a local Qwen snapshot."""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import time
import threading
from collections import Counter
from ctypes import wintypes
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"

ROOT = Path(__file__).resolve().parent
FROZEN = ROOT.parent / "generation_config_experiment" / "RUN_MANIFEST.json"
SYSTEM_PROMPT = (
    "Answer the user's question using only the supplied manual evidence. Give a direct and concise "
    "explanation. For comparisons, explain similarities and differences together. Preserve relevant "
    "technical conditions and safety qualifications. Do not introduce unsupported information. "
    "If the evidence does not establish an answer, say so."
)
CASES = ("C01", "F01", "P03", "E02", "U01")


class ProcessMemory(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD), ("page_faults", wintypes.DWORD),
        *((name, ctypes.c_size_t) for name in (
            "peak_working_set", "working_set", "quota_peak_paged_pool", "quota_paged_pool",
            "quota_peak_nonpaged_pool", "quota_nonpaged_pool", "pagefile", "peak_pagefile",
        )),
    ]


class PhysicalMemory(ctypes.Structure):
    _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD)] + [
        (name, ctypes.c_ulonglong) for name in (
            "total", "available", "total_page", "available_page",
            "total_virtual", "available_virtual", "extended",
        )
    ]


def available_ram():
    data = PhysicalMemory()
    data.length = ctypes.sizeof(data)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(data)):
        raise OSError("Windows could not report available physical RAM")
    return data.available


class RamGuard:
    def __init__(self, minimum):
        self.minimum = minimum
        self.lowest = available_ram()
        self.stop = threading.Event()
        self.loading = True
        threading.Thread(target=self.watch, daemon=True).start()

    def watch(self):
        consecutive = 0
        while not self.stop.wait(0.5):
            free = available_ram()
            self.lowest = min(free, self.lowest)
            consecutive = consecutive + 1 if free < self.minimum else 0
            if consecutive == 3:
                self.stop.set()
                if self.loading:
                    print("Stopped during model loading: available RAM stayed under 1 GiB.", flush=True)
                    os._exit(75)
                return


def memory(device, torch):
    result = {}
    if os.name == "nt":
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        get_memory = ctypes.WinDLL("psapi", use_last_error=True).GetProcessMemoryInfo
        get_memory.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessMemory), wintypes.DWORD]
        get_memory.restype = wintypes.BOOL
        data = ProcessMemory()
        data.cb = ctypes.sizeof(data)
        if get_memory(kernel.GetCurrentProcess(), ctypes.byref(data), data.cb):
            result["rss_bytes"] = data.working_set
            result["peak_rss_bytes_since_process_start"] = data.peak_working_set
    if device.type == "cuda":
        result["cuda_allocated_bytes"] = torch.cuda.memory_allocated(device)
        result["cuda_peak_allocated_bytes"] = torch.cuda.max_memory_allocated(device)
    return result


def snapshot(path):
    path = path.resolve()
    files = {"config.json", "generation_config.json", "tokenizer_config.json",
             "tokenizer.json", "model.safetensors.index.json"}
    index = path / "model.safetensors.index.json"
    if index.is_file():
        files.update(json.loads(index.read_text(encoding="utf-8"))["weight_map"].values())
    missing = sorted(name for name in files if not (path / name).is_file())
    if missing:
        raise SystemExit(f"Incomplete local model snapshot at {path}: {', '.join(missing)}")
    config = json.loads((path / "config.json").read_text(encoding="utf-8"))
    if config.get("model_type") != "qwen2" or config.get("hidden_size") != 2048 or config.get("num_hidden_layers") != 36:
        raise SystemExit("Snapshot configuration does not match Qwen2.5-3B")
    return path, sum((path / name).stat().st_size for name in files)


def messages(case):
    pieces = []
    for identifier in case["serialized_evidence_ids"]:
        unit = case["verified_evidence"][identifier]
        pages = ", ".join(map(str, unit["pdf_pages"]))
        pieces.append(f"{unit['manual_name']} · PDF page {pages}\n{unit['text']}")
    context = "\n\n".join(pieces)
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Manual evidence:\n{context}\n\nQuestion: {case['question']}"},
    ]


def emit(stream, row):
    stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    stream.flush()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--model-dir", type=Path, default=ROOT / "model")
    cli.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    cli.add_argument("--preflight", action="store_true")
    args = cli.parse_args()

    path, disk_bytes = snapshot(args.model_dir)
    frozen = json.loads(FROZEN.read_text(encoding="utf-8"))
    if tuple(frozen["question_order"]) != CASES:
        raise SystemExit("Frozen case order changed")
    inputs = [(key, messages(frozen["cases"][key])) for key in CASES]
    if args.preflight:
        print(f"Snapshot files present, {disk_bytes:,} bytes. Five frozen cases ready.")
        return

    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer, StoppingCriteria, StoppingCriteriaList

    device = torch.device(args.device)
    if device.type == "cuda" and not torch.cuda.is_available():
        raise SystemExit("This torch installation cannot access CUDA")
    tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True, trust_remote_code=False)
    if not tokenizer.chat_template:
        raise SystemExit("Snapshot tokenizer has no official chat template")
    torch.manual_seed(0)
    if device.type == "cpu":
        torch.set_num_threads(min(6, os.cpu_count() or 1))
    required_to_start = disk_bytes + 2 * 2**30
    free_before_load = available_ram()
    if free_before_load < required_to_start:
        raise SystemExit(
            f"Available RAM {free_before_load / 2**30:.2f} GiB is below the "
            f"{required_to_start / 2**30:.2f} GiB pre-load threshold."
        )
    guard = RamGuard(2**30)

    class LowMemoryStop(StoppingCriteria):
        def __call__(self, input_ids, scores, **kwargs):
            return guard.stop.is_set()

    started = time.perf_counter()
    model = AutoModelForCausalLM.from_pretrained(
        path, dtype="auto", local_files_only=True, trust_remote_code=False,
        use_safetensors=True,
    ).to(device).eval()
    load_seconds = time.perf_counter() - started
    guard.loading = False
    dtypes = Counter()
    for param in model.parameters():
        dtypes[str(param.dtype)] += param.numel()

    result_path = ROOT / f"results-{time.time_ns()}.jsonl"
    with result_path.open("x", encoding="utf-8") as output:
        emit(output, {
            "type": "run", "model": "Qwen/Qwen2.5-3B-Instruct", "snapshot": str(path),
            "disk_bytes": disk_bytes, "device": str(device), "parameters_by_dtype": dict(dtypes),
            "torch": torch.__version__, "transformers": transformers.__version__,
            "load_seconds": load_seconds, "memory_after_load": memory(device, torch),
            "available_ram_before_load_bytes": free_before_load, "lowest_available_ram_bytes": guard.lowest,
            "cpu_threads": torch.get_num_threads(),
            "generation": {"do_sample": False, "max_new_tokens": 512, "seed": 0},
        })
        for key, conversation in inputs:
            if guard.stop.is_set() or available_ram() < guard.minimum:
                emit(output, {"type": "memory_stop", "before_case": key, "lowest_available_ram_bytes": guard.lowest})
                return
            encoded = tokenizer.apply_chat_template(
                conversation, tokenize=True, add_generation_prompt=True,
                return_dict=True, return_tensors="pt",
            ).to(device)
            input_tokens = encoded["input_ids"].shape[-1]
            if device.type == "cuda":
                torch.cuda.synchronize(device)
                torch.cuda.reset_peak_memory_stats(device)
            started = time.perf_counter()
            with torch.inference_mode():
                sequence = model.generate(
                    **encoded, do_sample=False, max_new_tokens=512,
                    stopping_criteria=StoppingCriteriaList([LowMemoryStop()]),
                )
            if device.type == "cuda":
                torch.cuda.synchronize(device)
            seconds = time.perf_counter() - started
            ids = sequence[0, input_tokens:].tolist()
            emit(output, {
                "type": "answer", "id": key, "messages": conversation,
                "answer": tokenizer.decode(ids, skip_special_tokens=True),
                "raw_decoded": tokenizer.decode(ids, skip_special_tokens=False),
                "generated_token_ids": ids, "prompt_tokens": input_tokens,
                "generated_tokens": len(ids), "seconds": seconds,
                "memory": memory(device, torch), "hit_token_limit": len(ids) >= 512,
                "lowest_available_ram_bytes": guard.lowest, "memory_stop": guard.stop.is_set(),
            })
            if guard.stop.is_set():
                print("Stopped after recording the partial response because available RAM stayed under 1 GiB.", flush=True)
                return
            print(f"{key} {seconds:.2f}s · {input_tokens} prompt / {len(ids)} generated tokens", flush=True)
    guard.stop.set()
    print(result_path)


if __name__ == "__main__":
    main()
