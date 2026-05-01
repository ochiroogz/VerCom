# 🎓 VerCom — Video Knowledge Ingestion Pipeline

> 5 YouTube link → бүрэн structured knowledge base. Нэг л run хийсний дараа
> Phase 2 агентууд `search.py`-аар тэр мэдлэгийг шууд асуух боломжтой.

---

## 🧩 Архитектур

```
                  ┌──────────────┐
   YouTube URL ──►│  yt-dlp      │──► video.mp4 + audio.mp3
                  └──────────────┘
                         │
        ┌────────────────┴───────────────┐
        ▼                                ▼
 ┌──────────────┐                ┌────────────────┐
 │ Whisper (ko) │                │ PySceneDetect  │
 │ large-v3     │                │ + cv2 keyframe │
 └──────┬───────┘                └────────┬───────┘
        │                                 │
        │ transcript.json                 │ scene_NNNN_tNs.jpg × N
        │ transcript.md                   │
        │                                 ▼
        │                         ┌──────────────────┐
        │                         │  Claude Vision   │
        │                         │  description+OCR │
        │                         └────────┬─────────┘
        │                                  │ frame_descriptions.json
        ▼                                  ▼
        └─────────────► Chunker ◄──────────┘
                  (timestamp align)
                          │
                          ▼ list[Chunk]
                ┌─────────────────────┐
                │ Voyage Multimodal-3 │
                │  text + image embed │
                └──────────┬──────────┘
                           │
                ┌──────────┴───────────┐
                ▼                      ▼
          chunks.jsonl           FAISS index
                                       │
                                       ▼
                              search.py (RAG)
                          ◄──── used by Phase 2 agents
```

---

## ⚡ Quick Start (5 минутад setup, нэг шөнө гүйцэтгэнэ)

### 1. Dependencies

```powershell
cd D:\VerticalCom\VerCom
.\venv\Scripts\Activate.ps1
pip install -r requirements-ingest.txt

# FFmpeg (Whisper + yt-dlp-д шаардлагатай)
# winget install Gyan.FFmpeg
# эсвэл https://www.gyan.dev/ffmpeg/builds/ татаад PATH-д нэмнэ
```

### 2. API key-ууд `.env`-д

```bash
ANTHROPIC_API_KEY=sk-ant-...
VOYAGE_API_KEY=pa-...
```

> **Voyage**: [voyageai.com](https://voyageai.com) — бүртгүүлж 1M token free trial.
> **Anthropic**: [console.anthropic.com](https://console.anthropic.com)

### 3. 5 link бэлдэх

`urls.txt` файл үүсгэж:

```
# 01-business-model
https://www.youtube.com/watch?v=...
# 02-sourcing-pipeline
https://www.youtube.com/watch?v=...
# 03-platform-matrix
https://www.youtube.com/watch?v=...
# 04-inventory-risk
https://www.youtube.com/watch?v=...
# 05-top-exposure
https://www.youtube.com/watch?v=...
```

### 4. Нэг команд → бүгд хийгдэнэ

```powershell
python -m scripts.ingest_video.pipeline ingest --urls-file urls.txt
```

→ Pipeline нь:
1. **yt-dlp**: Видео + audio татна (~2–10 мин/видео)
2. **Whisper large-v3**: Korean transcribe (~10–60 мин/видео GPU/CPU-аас хамаарна)
3. **PySceneDetect**: Scene-уудыг таслаж keyframe ялгана (~1–3 мин/видео)
4. **Claude Vision**: Frame бүрд description + OCR (parallel, ~5–15 мин/видео)
5. **Chunker**: Timestamp align хийж `Chunk` объект гаргана
6. **Voyage Multimodal-3**: Text + Image нэгдсэн embedding (~2 мин/видео)
7. **Claude Opus**: Бүтэцтэй Markdown summary бичнэ (~30 сек/видео)

**Нийт 5 видеонд (2ц тус бүр):**
- GPU (RTX 3070+): ~2–3 цаг
- CPU only: ~6–10 цаг (overnight гүйлгэхэд яг таарна)

### 5. Хайх

```powershell
python -m scripts.ingest_video.search "사입삼촌 픽업 시간"
python -m scripts.ingest_video.search "Stage 1 inventory rule" --top 8
```

---

## 📂 Output structure

```
data/videos/<video_id>__<slug>/
├── video.mp4                          ← (raw, ~500MB-1GB)
├── audio.mp3                          ← (raw, ~150MB)
├── transcript.json                    ← structured Whisper output
├── transcript.md                      ← timestamped human-readable
├── frames/
│   ├── scene_0001_t00012s.jpg
│   ├── scene_0002_t00045s.jpg
│   └── ... (~100-300 frames/video)
├── frame_descriptions.json            ← Claude Vision output
├── chunks.jsonl                       ← Multimodal chunks + embeddings
├── SUMMARY.md                         ← ⭐ Claude Opus structured summary
└── .steps/
    ├── download.json
    ├── transcribe.json
    ├── scenes.json
    ├── vision.json
    ├── chunk.json
    ├── embed.json
    └── summary.json

docs/course-transcripts/
├── _index/                            ← Cross-video FAISS DB
│   ├── <video_id>.faiss
│   └── <video_id>.meta.jsonl
├── <video_id>__01-business-model.md   ← SUMMARY copies (kb)
├── <video_id>__02-sourcing.md
└── ...
```

---

## 💰 Cost Estimate

| Алхам | Per 2h video | 5 видеонд |
|---|---|---|
| Whisper (local) | 0 ₩ | 0 ₩ |
| yt-dlp / FFmpeg | 0 ₩ | 0 ₩ |
| Claude Vision (Sonnet, ~250 frames) | ~$0.30 | ~$1.50 |
| Claude Vision (Opus) | ~$3.00 | ~$15 |
| Voyage Multimodal-3 (~250 chunks) | ~$0.02 | ~$0.10 |
| Claude Opus summary | ~$0.20 | ~$1.00 |
| **Total (Sonnet vision)** | **~$0.52** | **~$2.60** |
| **Total (Opus vision)** | **~$3.22** | **~$16.10** |

> Default: `INGEST_VISION_MODEL=claude-sonnet-4-5` (cost-efficient).
> Хэрэв slide-уудад нарийн OCR хэрэгтэй бол `claude-opus-4-5`-руу шилжүүл.

`.env`-д `INGEST_MAX_FRAMES_PER_VIDEO=400`-аар cap-тай.

---

## 🔄 Resumable Execution

Pipeline дунд тасарвал (network drop, API rate limit, OOM…) дараа дахин run
хийхэд алхам бүрийн marker-ийг шалгаж дуусчихсан зүйлийг **давтахгүй**:

```powershell
# Дахин run хийхэд бүх алхмуудыг тус бүрд дахин шалгана
python -m scripts.ingest_video.pipeline ingest --urls-file urls.txt
```

Зөвхөн нэг алхам дахин гүйлгэх:

```powershell
# Vision-ийг forced re-run хийх
python -m scripts.ingest_video.pipeline ingest --urls-file urls.txt --force
```

Алхам-аар skip хийх (ялангуяа debug-д):

```powershell
python -m scripts.ingest_video.pipeline ingest \
    --skip-vision --skip-embed \
    https://youtu.be/XXX
```

Статус харах:

```powershell
python -m scripts.ingest_video.pipeline status
```

---

## 🔍 Хайлтын жишээ

```powershell
$ python -m scripts.ingest_video.search "Coordi 작성 시 주의사항"

╭─ #1 ───────────────────────────────────────────────────╮
│ Score: 0.847  •  Video: 03-탑노출-플레이북  •  At: 01:23:45  │
│                                                              │
│ 🎤 Audio: 코디 게시물은 처음 7일이 가장 중요한데...           │
│ 🖼  Frame: 강사가 Ably 코디 작성 화면을 보여주며...          │
│ 📋 OCR: 코디 작성 가이드 / 1. 첫 사진은...                  │
╰──────────────────────────────────────────────────────────╯
```

→ Phase 2-ийн **Coordi Designer agent** нь яг энэ chunk-ийг RAG-аар авч
strict prompt болгож Claude-аар coordi бичүүлэх боломжтой.

---

## 🧠 Phase 2-д ашиглах python API

```python
from scripts.ingest_video.search import _load_all_indexes, _embed_query
from scripts.ingest_video.config import get_settings

settings = get_settings()
indexes, metas = _load_all_indexes(settings.output_dir / "_index")

# Inside agent:
qv = _embed_query("Stage 2-руу шилжих критер юу вэ?", settings)
# ... search → top chunks → inject into agent prompt
```

Сүүлд `src/knowledge/rag.py` болгож wrapper хийх төлөвлөгөө бий.

---

## ⚠️ Анхаарах зүйлс

1. **Personal use only** — таны өөрийн худалдаж авсан BeoWolf course-ийн
   видеонуудыг local дээр learning data болгох. Илгээх / нийтлэхгүй.
2. **GPU сайн байх тусам** Whisper хэдхэн дахин хурдан ажиллана. RTX 3060
   ба түүнээс дээш бол `large-v3`-г 30 минут орчмын дотор бичээд дуусгана.
3. **Captcha / Sign-in only видео**: yt-dlp-д cookie дамжуулах хэрэгтэй
   болж магадгүй. `~/.config/yt-dlp/cookies.txt` (browser-аас export).
4. **Voyage rate limit**: free tier нь 3 RPM. Хэрэв 5 видеог нэг дор хийвэл
   embedding step бага зэрэг удаан болно (auto retry-тай).

---

## 🛠 Файлууд

| Файл | Зорилго |
|---|---|
| `models.py` | Pydantic dataclasses (VideoAsset, Scene, Chunk…) |
| `config.py` | `IngestSettings` (.env reader) |
| `downloader.py` | yt-dlp wrapper |
| `transcriber.py` | faster-whisper Korean transcribe |
| `scene_extractor.py` | PySceneDetect + cv2 fallback |
| `vision_describer.py` | Claude Vision async + OCR |
| `chunker.py` | Scene + transcript timestamp align |
| `embedder.py` | Voyage Multimodal-3 + FAISS |
| `summarizer.py` | Claude Opus structured Markdown |
| `pipeline.py` | Orchestrator + Typer CLI |
| `search.py` | Semantic search CLI |

---

## 🔮 Future improvements

- [ ] Cross-video summary (`SUMMARY_ALL.md`) — 5 видеоны мэдлэгийг нэгтгэсэн
      master playbook
- [ ] Streamlit UI — clickable timestamps + frame previews
- [ ] BM25 hybrid retrieval (FAISS + Korean tokenizer)
- [ ] Auto-tag chunks (rule / opinion / example / case-study)
- [ ] Re-embedding pipeline хэрвээ Voyage шинэ модел гарвал
