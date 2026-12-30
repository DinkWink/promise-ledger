"""Send work to Claude in half-price batches, with a hard spending stop.

How the stop works: before a batch is sent, we count its input tokens and assume every
request uses its full output allowance. That worst case is reserved in data/spend_log.json.
If reserved + spent would pass the cap in config.json, the work is not sent. When a batch
finishes, the reservation is replaced by the real cost. A crash leaves the reservation in
place, so the log can overstate spending but never understate it."""
import json, os, time, datetime, concurrent.futures as cf
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# US dollars per million tokens, batch rate. Pricing page read 2026-12-23.
PRICES = {"claude-haiku-5-5": (0.05, 0.25), "claude-sonnet-5-6": (1.0, 5.0), "claude-opus-5-6": (2.0, 10.0)}
HAIKU_LONG = (0.25, 1.25)      # Haiku price when a prompt is over 100,000 tokens
class BudgetStop(RuntimeError): pass

def price(model, tokens_in):
    return HAIKU_LONG if model == "claude-haiku-5-5" and tokens_in > 100_000 else PRICES[model]

def cost(model, usage):
    plain, write, read, out = (usage.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"))
    pi, po = price(model, plain + write + read)
    return (plain * pi + write * pi * 2 + read * pi * 0.1 + out * po) / 1e6

def make_client():
    """Uses an `ant auth login` sign-in, or ANTHROPIC_API_KEY from the environment or .env. Never prints it."""
    env = os.path.join(ROOT, ".env")
    if os.path.exists(env) and not os.environ.get("ANTHROPIC_API_KEY"):
        for line in open(env):
            if line.strip().startswith("ANTHROPIC_API_KEY="):
                os.environ["ANTHROPIC_API_KEY"] = line.split("=", 1)[1].strip().strip("\"'")
    import anthropic
    return anthropic.Anthropic()

class Runner:
    def __init__(self, client, run, cap=None, log=None, workdir=None, poll=30, say=print):
        self.c, self.run, self.poll, self.say = client, run, poll, say
        self.cap = cap if cap is not None else json.load(open(os.path.join(ROOT, "config.json")))["cap_usd"]
        self.log = log or os.path.join(ROOT, "data", "spend_log.json")
        self.dir = os.path.join(workdir or os.path.join(ROOT, "work", "runs"), run); os.makedirs(self.dir, exist_ok=True)
        self.rows = json.load(open(self.log)) if os.path.exists(self.log) else []
    def _save(self):
        os.makedirs(os.path.dirname(self.log), exist_ok=True)
        json.dump(self.rows, open(self.log + ".tmp", "w"), indent=1); os.replace(self.log + ".tmp", self.log)
    def committed(self): return sum(r["actual_usd"] if r["status"] == "settled" else r["reserved_usd"] for r in self.rows)
    def left(self): return self.cap - self.committed()
    def _path(self, stage): return os.path.join(self.dir, stage + ".results.jsonl")
    def results(self, stage):
        out = {}
        if os.path.exists(self._path(stage)):
            for line in open(self._path(stage)):
                r = json.loads(line); out.setdefault(r["id"], []).append(r)
        return out
    def good(self, stage): return {i: x["data"] for i, rs in self.results(stage).items() for x in rs if x["ok"]}

    def _collect(self, row):
        while True:
            b = self.c.messages.batches.retrieve(row["batch_id"])
            if b.processing_status == "ended": break
            self.say(f"  waiting for {row['stage']} batch: {b.request_counts.processing} left"); time.sleep(self.poll)
        total, seen = 0.0, {(r["id"], r["batch"]) for rs in self.results(row["stage"]).values() for r in rs}
        with open(self._path(row["stage"]), "a") as f:
            for x in self.c.messages.batches.results(row["batch_id"]):
                rec = {"id": x.custom_id, "batch": row["batch_id"], "ok": False, "why": x.result.type, "data": None, "usd": 0.0}
                if x.result.type == "succeeded":
                    m = x.result.message; u = m.usage.model_dump() if hasattr(m.usage, "model_dump") else dict(m.usage)
                    rec.update(usd=cost(row["model"], u), why=m.stop_reason, tokens_in=u.get("input_tokens"), tokens_out=u.get("output_tokens"))
                    texts = [b.text for b in m.content if b.type == "text"]
                    if m.stop_reason == "end_turn" and texts:
                        try: rec.update(data=json.loads(texts[-1]), ok=True)
                        except ValueError: rec["why"] = "bad json"
                total += rec["usd"]
                if (rec["id"], rec["batch"]) not in seen: f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        row.update(status="settled", actual_usd=round(total, 6), finished=datetime.datetime.now().isoformat(timespec="seconds")); self._save()

    def stage(self, stage, requests, tries=2):
        """requests: {id: params}. Returns {id: parsed JSON}. Safe to run again after a crash."""
        for row in self.rows:
            if row["run"] == self.run and row["stage"] == stage and row["status"] == "submitted": self._collect(row)
        while True:
            past = self.results(stage); todo = {}
            for i, p in requests.items():
                rs = past.get(i, [])
                if any(r["ok"] for r in rs) or len(rs) >= tries: continue
                todo[i] = dict(p, max_tokens=p["max_tokens"] * 2) if rs and rs[-1]["why"] == "max_tokens" else p
            if not todo: break
            def worst(item):
                i, p = item
                n = self.c.messages.count_tokens(**{k: v for k, v in p.items() if k != "max_tokens"}).input_tokens * 1.05 + 200
                pi, po = price(p["model"], n); return i, (n * pi + p["max_tokens"] * po) / 1e6
            with cf.ThreadPoolExecutor(6) as ex: w = dict(ex.map(worst, todo.items()))
            wave, res, size = [], 0.0, 0
            for i in todo:
                n = len(json.dumps(todo[i]))                                    # a batch may not be over 256 MB, and page pictures add up
                if res + w[i] <= self.left() and size + n <= 150_000_000: wave.append(i); res += w[i]; size += n
            if not wave: raise BudgetStop(f"Stopped before spending more. Cap ${self.cap:.2f}, used or reserved ${self.committed():.2f}, {len(todo)} '{stage}' requests not sent.")
            model = todo[wave[0]]["model"]; assert all(todo[i]["model"] == model for i in wave)
            row = dict(run=self.run, stage=stage, model=model, requests=len(wave), reserved_usd=round(res, 6), actual_usd=None, status="reserved",
                       batch_id=None, started=datetime.datetime.now().isoformat(timespec="seconds"), finished=None)
            self.rows.append(row); self._save()
            self.say(f"  {stage}: sending {len(wave)} of {len(todo)} requests, worst case ${res:.2f}, left before cap ${self.left():.2f}")
            b = self.c.messages.batches.create(requests=[{"custom_id": i, "params": todo[i]} for i in wave])
            row.update(batch_id=b.id, status="submitted"); self._save(); self._collect(row)
            self.say(f"  {stage}: cost ${row['actual_usd']:.3f}, total so far ${self.committed():.2f}")
        good = self.good(stage); bad = [i for i in requests if i not in good]
        if bad: self.say(f"  {stage}: {len(bad)} requests gave no usable answer and are logged as gaps: {bad[:5]}")
        return {i: good[i] for i in requests if i in good}
