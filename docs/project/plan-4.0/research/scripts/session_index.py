"""Prototype of the session index (plan Part 3b). Standard library only.
It measures the cost to build the index from a transcript and to rank one query."""
import glob, math, re, sys, time
from collections import Counter, defaultdict

WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|\d+")
PART = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+")

def tokens(text):
    """Each identifier gives itself and its parts: getUserName -> getusername, get, user, name."""
    out = []
    for word in WORD.findall(text):
        out.append(word.lower())
        parts = [p.lower() for piece in word.split("_") for p in PART.findall(piece)]
        if len(parts) > 1:
            out.extend(parts)
    return out

class SessionIndex:
    def __init__(self):
        self.items = []                      # one item for each turn: (task, turn, text)
        self.counts = []                     # token counts of each item
        self.postings = defaultdict(list)    # token -> item numbers
        self.total_len = 0

    def add(self, task, turn, text):
        count = Counter(tokens(text))
        number = len(self.items)
        self.items.append((task, turn, text))
        self.counts.append(count)
        self.total_len += sum(count.values())
        for token in count:
            self.postings[token].append(number)

    def rank(self, query, limit=10, k1=1.2, b=0.75):
        mean_len = self.total_len / len(self.items)
        scores = defaultdict(float)
        for token in set(tokens(query)):
            found = self.postings.get(token, [])
            if not found:
                continue
            idf = math.log(1 + (len(self.items) - len(found) + 0.5) / (len(found) + 0.5))
            for number in found:
                tf = self.counts[number][token]
                length = sum(self.counts[number].values())
                scores[number] += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * length / mean_len))
        return sorted(scores, key=lambda n: (-scores[n], -n))[:limit]

if __name__ == "__main__":
    assert tokens("getUserName in text_utils.py") == [
        "getusername", "get", "user", "name", "in", "text_utils", "text", "utils", "py"]
    files = sorted(glob.glob(sys.argv[1] + "/**/*.go", recursive=True))[:400]
    chunks = [open(f, errors="replace").read()[:6000] for f in files]   # one tool result of about 1,500 tokens each
    start = time.perf_counter()
    index = SessionIndex()
    for number, chunk in enumerate(chunks):
        index.add(task=number // 20, turn=number, text=chunk)
    built = time.perf_counter() - start
    start = time.perf_counter()
    for _ in range(20):
        top = index.rank("classifyAgentTier returns the wrong tier for a test file")
    ranked = (time.perf_counter() - start) / 20
    chars = sum(len(c) for c in chunks)
    print(f"items={len(chunks)} chars={chars} about_tokens={chars // 4} distinct_tokens={len(index.postings)}")
    print(f"build={built * 1000:.0f} ms  one_query={ranked * 1000:.1f} ms")
    print("top item defines the name:", "func classifyAgentTier" in index.items[top[0]][2], files[top[0]].split("/")[-1])
