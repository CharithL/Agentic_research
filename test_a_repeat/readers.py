"""How each model reads one paper for one request.

A reader gets jobs (request, title, abstract) and returns, for each job, the
probability that the paper fits the request. Both models are asked the same
thing: whether the paper "fully satisfies the detailed requirements of the user
query". Those are the words of PaSa's own instruction.
"""
import sys
import threading
import time
from pathlib import Path

MIN_BATCH = 2048          # tokens in the smallest batch worth trying


class OutOfMemory(Exception):
    pass


def quiet():
    """The Transformers library would print a warning for every question."""
    from transformers.utils import logging
    logging.set_verbosity_error()
    logging.disable_progress_bar()


def smaller_batches(attempt, get, put):
    """Run attempt(). When the GPU is full, halve the batch size and try again."""
    import torch
    while True:
        try:
            return attempt()
        except torch.cuda.OutOfMemoryError:
            pass                  # leave this block first, so the failed batch can be freed
        torch.cuda.empty_cache()
        if get() // 2 < MIN_BATCH:
            raise OutOfMemory("The GPU is full even with very small batches.")
        put(get() // 2)
        print(f"GPU full. Going on with batches of {get()} tokens.", flush=True)


class Decider:
    """Perplexity's Decider v1.3, original size, run with Perplexity's own loader.

    The loader's default route is used. It is the one behind the published scores.
    """

    name = "decider"
    title = "Perplexity Decider v1.3 (27B)"
    repo = "perplexity-ai/pplx-decider-v1.3"
    revision = "1e8da83870a39a7213293b152d895c69ca8182e1"
    skip = ["locate-span/*"]      # an extra for marking text, not used here
    question = "Does the paper fully satisfy the detailed requirements of the user query?"

    def __init__(self, folder, device="cuda", batch_tokens=32768):
        quiet()
        sys.path.insert(0, str(Path(folder) / "source" / "src"))
        from pplx_decider import Decider as Loader
        self.model = Loader.from_pretrained(
            Path(folder), device=device, batch_tokens=batch_tokens, locate=False)

    def request(self, query, title, abstract):
        paper = {"title": title}
        if abstract:
            paper["abstract"] = abstract
        return {"state": {"user_query": query, "paper": paper},
                "questions": {"fits": {"type": "noul", "instructions": self.question}}}

    def _batch(self, tokens):
        self.model.batch_tokens = tokens

    def read(self, jobs):
        requests = [self.request(*job) for job in jobs]
        replies = smaller_batches(lambda: self.model.decide(requests),
                                  lambda: self.model.batch_tokens, self._batch)
        return [reply["answers"]["fits"]["noul"] for reply in replies]


class Pasa:
    """PaSa's Selector, run the way its makers run it.

    The prompt is "get_selected" in PaSa's agent_prompt.json, and the scoring follows
    infer_score in its models.py: the probability that the first word is "True".
    Both files: github.com/bytedance/pasa, commit 2aaa6a9, Apache License 2.0.
    """

    name = "pasa"
    title = "PaSa Selector (7B)"
    repo = "bytedance-research/pasa-7b-selector"
    revision = "862b9fc2f7b5dff81b0c61b4d2bef279895de762"
    skip = ["pytorch_model.bin"]  # the same weights a second time
    prompt = (
        "You are an elite researcher in the field of AI, conducting research on {user_query}. "
        "Evaluate whether the following paper fully satisfies the detailed requirements of the "
        "user query and provide your reasoning. Ensure that your decision and reasoning are "
        "consistent.\n\nSearched Paper:\nTitle: {title}\nAbstract: {abstract}\n\n"
        "User Query: {user_query}\n\nOutput format: Decision: True/False\nReason:... \nDecision:")

    def __init__(self, folder, device="cuda", batch_tokens=32768):
        from transformers import AutoModelForCausalLM, AutoTokenizer
        quiet()
        self.device, self.batch_tokens = device, batch_tokens
        self.tokenizer = AutoTokenizer.from_pretrained(folder, padding_side="left")
        self.model = AutoModelForCausalLM.from_pretrained(folder, dtype="auto").to(device).eval()
        self.true_id = self.tokenizer.convert_tokens_to_ids("True")

    def request(self, query, title, abstract):
        return self.prompt.format(user_query=query, title=title, abstract=abstract)

    def _batch(self, tokens):
        self.batch_tokens = tokens

    def _batches(self, prompts):
        """Prompts of similar length together, each padded batch within batch_tokens."""
        size = [len(ids) for ids in self.tokenizer(prompts)["input_ids"]]
        group = []
        for i in sorted(range(len(prompts)), key=size.__getitem__):
            if group and (len(group) + 1) * size[i] > self.batch_tokens:
                yield group
                group = []
            group.append(i)
        yield group

    def _read(self, prompts):
        import torch
        answers = [None] * len(prompts)
        with torch.inference_mode():
            for group in self._batches(prompts):
                inputs = self.tokenizer([prompts[i] for i in group], return_tensors="pt",
                                        padding=True, truncation=True).to(self.device)
                out = self.model.generate(
                    input_ids=inputs.input_ids, attention_mask=inputs.attention_mask,
                    max_new_tokens=1, output_scores=True, return_dict_in_generate=True,
                    do_sample=False)
                true = out.scores[0].softmax(dim=-1)[:, self.true_id].float().cpu().tolist()
                for i, p in zip(group, true):
                    answers[i] = p
        return answers

    def read(self, jobs):
        if not jobs:
            return []
        prompts = [self.request(*job) for job in jobs]
        return smaller_batches(lambda: self._read(prompts), lambda: self.batch_tokens, self._batch)


READERS = {r.name: r for r in (Decider, Pasa)}


def download(reader, folder, every=30):
    """Fetch the pinned version of a model. It needs no account and no key."""
    from huggingface_hub import snapshot_download
    folder, done = Path(folder), threading.Event()

    def progress():
        while not done.wait(every):
            try:
                size = sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())
                print(f"  {size / 1e9:.1f} GB here", flush=True)
            except OSError:
                pass              # a file was renamed while it was being counted

    threading.Thread(target=progress, daemon=True).start()
    try:
        for tries_left in (4, 3, 2, 1, 0):      # a repeated try goes on from the files already here
            try:
                snapshot_download(reader.repo, revision=reader.revision, local_dir=folder,
                                  ignore_patterns=reader.skip, token=False)
                return folder
            except Exception as e:
                if not tries_left:
                    raise
                print(f"  The download broke off ({type(e).__name__}). Trying again.", flush=True)
                time.sleep(every)
    finally:
        done.set()
