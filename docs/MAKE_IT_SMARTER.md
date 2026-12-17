# Making Kuzmix AI smarter — offline-first, ₦0 running cost

No paid API keys. Everything below is free/open-source or keyless, and the app
degrades gracefully to the offline core when the internet is unavailable.

## 1. Local LLM — the real "brain" (free, fully offline)

A retrieval database can look up facts; an LLM can *explain, reason and write*.
Run one on the same laptop with no keys and no cloud:

| Option | How | RAM |
|---|---|---|
| **Ollama** (easiest) | install `ollama.com`, then `ollama pull qwen2.5:3b` and keep it running | ~2 GB |
| **llama-cpp-python + GGUF** | `pip install llama-cpp-python`, choose a `.gguf` in Profile → AI Model | ~2 GB (3B Q4) |
| Bigger (if RAM allows) | `qwen2.5:7b`, `llama3.1:8b` Q4 | ~4.5 GB |

Good free small models (GGUF): **Qwen2.5-3B-Instruct**, **Llama-3.2-3B-Instruct**,
**Phi-3.5-mini**, **Gemma-2-2B**. Quantised Q4_K_M keeps them ~1.8–2.4 GB.

**How Kuzmix uses it (RAG):** the existing SQLite engine retrieves the best
concepts/notes, then the local LLM writes the answer grounded in that context.
No internet, no API key, answers stay on the computer.

Wired in: `desktop/local_llm.py` (Ollama auto-detect + GGUF path),
Profile → AI Model → *Choose GGUF model… / Re-check Ollama*.
Without a model the app works exactly as before.

## 2. Online *keyless* sources (only when enabled, cached, attributed)

| Need | Service | Key? |
|---|---|---|
| General knowledge | Wikipedia REST | none |
| Current news | Wikinews | none |
| Weather | Open-Meteo | none |
| Word definitions | dictionaryapi.dev | none |
| Translation | MyMemory | none |
| Books | Open Library | none |
| Exchange rates | Frankfurter (ECB) | none |

All optional behind **Profile → Online knowledge**. Note: some of these hosts
were unreachable from this laptop's DNS; the app falls back cleanly.

## 3. Retrieval quality already in place
- Four-tier FTS (phrase → OR → inflections → prefix), stemming, British↔American
  folding, Nigerian slang, typo tolerance, coverage ranking, context follow-ups.
- 3,192 concepts, 156 curated answers, 51,681 lesson chunks, 31,102 Bible verses.

## 4. Next steps (highest value first)
1. **Semantic search with local embeddings** — `all-MiniLM-L6-v2` ONNX (~80 MB,
   runs on CPU via `onnxruntime`) to match paraphrases ("how plants feed" →
   photosynthesis). Hybrid with FTS.
2. **Bigger offline corpus from open data** — Simple English Wikipedia / Wikibooks
   / OpenStax extracts under CC licences into the same SQLite-FTS format.
3. **Offline speech** — `whisper.cpp` tiny/base for voice input; Piper for neural
   TTS voices.
4. **Tool-use loop for the local LLM** — let the model call the calculator,
   weather, Bible and search functions, then answer.

## Why not "15% of ChatGPT"?
That is billions of facts plus generative reasoning. The combination above
(local 3B LLM + RAG over the knowledge core + keyless utilities) is the
realistic free path to a genuinely useful general assistant.
