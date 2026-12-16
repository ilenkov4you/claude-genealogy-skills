# Claude Genealogy Skills — Belarus and Russia

Skills and an agent for [Claude Code](https://claude.com/claude-code) that help with archival family-history research in **Belarus and Russia**: reading handwritten archive scans, OCR of large microfilm and book PDFs, searching online genealogy databases, drafting requests to archives, and keeping a catalog of online sources. They also work in GitHub Copilot CLI and other agents that read `SKILL.md`. Comes with a ready catalog of 217 online sources for Belarus, focused on the Mogilev region.

The database search, the archive requests and the catalog are built for Belarus and Russia. Transcription, mass OCR, the scan reader and the catalog-building method work for any country; transcription is tuned for documents of the Russian Empire and the USSR. The **Built for** column below shows which is which.

![Claude Code reads a handwritten 1876 marriage search with the archive-transcription skill](docs/demo.gif)

*Claude Code with the `archive-transcription` skill on a marriage search from Novy Sverzhen, 1876 (National Library of Belarus, via Wikimedia Commons, public domain). The run took 1 min 25 s; the terminal part is sped up about 14 times.*

## What problem it solves

Archival family-history research fails in a few predictable ways, and each skill is built around one of them:

- **A plausible misreading becomes a "fact".** A wrong surname, date or village name read from a handwritten page goes into the family tree and misleads the search for years. The transcription skill reads only the needed record, gives every name and date a second, separate reading, and marks anything uncertain with `(?)`.
- **A namesake is taken for a relative.** Databases return dozens of people with the same surname. The database skill filters matches by place and years with a script and records "relationship unknown" instead of guessing.
- **"Not found" is recorded without the database's limits.** A month later such a note reads like a closed question. Every empty result is written down with the exact queries and what the database cannot show.
- **Requests to archives are repeated or misdirected.** An archive answers in months, so asking again for something already refused, or using an unchecked call number, costs time and money. The request skill checks the request log and verifies call numbers against the archive's own catalog.
- **Raw OCR text is quoted as a source.** Machine-recognized text is used only to find the right frame; every finding is checked against the image before it counts.

## What's inside

| Path | Built for | What it does |
|---|---|---|
| `.claude/skills/archive-transcription/` | any country; tuned for Russian-language documents | Transcribes archive scans and photos (metrical books, revision lists, household lists, personal files, questionnaires, pre-1918 orthography). Scripts (Swift on macOS, Python on Windows and Linux) turn PDF/TIFF/JPEG into oriented pages, previews and enlarged strips; Claude reads only the needed record and fills a template with facts and suggested tree edits. |
| `.claude/skills/bulk-ocr/` | any country | Mass OCR of PDFs and scan folders with hundreds or thousands of pages (NARA microfilm rolls, captured German records, printed memorial books, inventories) with macOS Vision or, on Windows and Linux, Tesseract. Runs detached in the background, resumes after interruption, keeps a download/OCR queue, and searches the result with fuzzy matching. |
| `.claude/skills/genealogy-db-search/` | Belarus and Russia | Search in online databases and archive catalogs (gwar.mil.ru, Yandex Archive Search, hryc.by, Velikie Opisi, Open List, OBD Memorial, Pamyat Naroda, Partizany Belarusi, Arolsen, SODDNAF/sodd.by, FamilySearch, VGD forum): which database for which period, pitfalls and limits of each, how to tell relatives from namesakes, how to record empty results. Includes empty templates for surname variants and place names. |
| `.claude/skills/archive-request/` | Belarus and Russia | Drafts letters to archives (NIAB, NARB, regional archives of Belarus, GARF, RGIA, RGVIA, TsAMO and others), orders to researchers with archive access, and requests to acquaintances. Checks what was already asked, picks the archive by institution and period, verifies call numbers, and keeps a request log. Never sends anything itself. |
| `.claude/skills/genealogy-sources-catalog/` | any region; the agent brief has Belarus as the example | Builds and maintains a catalog of online sources for a region: collects every domain the project already knows, gives categories to web-search agents with a ready brief, merges their tables without duplicates, and checks links. |
| `.claude/agents/scan-reader.md` | any country | A sub-agent that reads batches of scans (up to 10 records or 20 frames per run) following the transcription skill and writes results to a file as it goes. |
| `catalog/belarus-sources.md` | Belarus | Catalog of 217 online sources for genealogy in Belarus in 21 categories: archives, finding aids, local authorities, church, museums, libraries, newspapers, repositories, databases (Belarus, wars, repressions), cemeteries, maps, trees and DNA, forums, social media groups, local historians, researchers for hire, public cloud folders. Strongest on the Mogilev region. Compiled 29–31 October 2026; links checked 30 November 2026. |

Skill texts, letter templates and the catalog are in Russian: the archives of Belarus and Russia are queried in Russian, and letters to them are written in Russian. Claude follows the skills in whatever language you talk to it.

## How to install

1. Copy the skills you need into your project:
   ```bash
   mkdir -p <your-project>/.claude/skills <your-project>/.claude/agents
   cp -R .claude/skills/archive-transcription <your-project>/.claude/skills/
   cp -R .claude/skills/bulk-ocr <your-project>/.claude/skills/
   cp -R .claude/skills/genealogy-db-search <your-project>/.claude/skills/
   cp -R .claude/skills/archive-request <your-project>/.claude/skills/
   cp -R .claude/skills/genealogy-sources-catalog <your-project>/.claude/skills/
   cp .claude/agents/scan-reader.md <your-project>/.claude/agents/
   ```
   To use them in every project, copy them to `~/.claude/skills/` and `~/.claude/agents/` instead.

   **GitHub Copilot CLI, Gemini CLI and other agents that read `SKILL.md`** install the five skills with one command:
   ```bash
   npx skills add ilenkov4you/claude-genealogy-skills
   ```
   It asks which agents to install for (or name them: `-a github-copilot gemini-cli`). The skills follow the open [Agent Skills](https://agentskills.io) format; where a skill mentions `CLAUDE.md`, other agents use their own project file (`AGENTS.md`, `GEMINI.md`). The `scan-reader` agent is for Claude Code only; other agents read scans in their main session.

   Checked on macOS in December 2026 with GitHub Copilot CLI 1.0.127 and Gemini CLI 0.73.0. Both found the skills and ran their scripts. In Copilot all five skills did their job as in Claude Code: it read a name on a scan and reread it on a separate enlarged crop, ran OCR in the background, searched Open List and logged the empty result with the queries, drafted an archive request and added it to the request log, and checked the catalog's links. For Gemini, see [Limitations](#limitations).
2. Optionally copy `catalog/belarus-sources.md` into your project as the start of your own catalog and note its path in your project's `CLAUDE.md`.
3. Fill in `genealogy-db-search/references/names.md` (surname variants) and `places.md` (villages, spellings, administrative history). They ship as empty templates with a made-up example row.
4. Start Claude Code in the project and ask in plain words: "transcribe this scan", "search the databases for …", "draft a request to NIAB", "OCR this microfilm roll and find …". The skills trigger on such requests.

### Project layout the skills expect

The skills write into a research project with these files. Names are in Russian; if yours differ, rename them in the skills. You don't need to create them in advance: if a file or folder is missing, the skill creates it on first use.

| File or folder | Purpose |
|---|---|
| `CLAUDE.md` | Project rules: every fact has a source; marks `[предание]` (family lore without a document), `[гипотеза]` (hypothesis), `[ДНК]` (DNA evidence), `(?)` (uncertain reading); no passport data, home addresses or phone numbers in notes; the family tree is edited only by you. |
| `люди/` | One card per key person: dates with sources, discrepancies, documents, open questions, "searched — not found". |
| `расшифровки/` | Transcriptions made with the template. |
| `Журнал поиска.md` | Search log by branch: what was searched, where nothing was found, what was requested. |
| `Справка по поиску.md` | Overview: branches, plan, map of files. |
| `Запросы в архивы.md` | Request log and the "what to request next" table. |
| `Дерево — что исправить.md` | Suggested edits for your family tree. |
| `журнал/ГГГГ-ММ-ДД.md` | Session log. |
| `tools/ocr-terms.txt` | Search terms for OCR text, one per line, with transliterations. |

## Requirements

- **Claude Code** with skills and sub-agents. The `scan-reader` agent runs on the `sonnet` model and uses project memory. Or another agent that reads `SKILL.md`, with Node.js for `npx skills add`.
- **Python 3.9+** for the search and catalog scripts (standard library only), and on Windows and Linux also for the scan and OCR scripts.
- **Scan preparation** in `archive-transcription` (pages, previews, strips, enlarged fragments):
  - macOS: Swift scripts that use PDFKit and Core Image, compiled on first run with `swiftc` from the Xcode Command Line Tools (`xcode-select --install`).
  - Windows and Linux: the same scripts in Python, with the same options and output files. Install their libraries once with `pip install Pillow PyMuPDF` (add `pillow-heif` for iPhone HEIC photos). The Python scripts also work on macOS.
- **Mass OCR** in `bulk-ocr`:
  - macOS: the built-in Vision framework via a Swift script; `caffeinate`, `nohup` and `perl` (shipped with macOS) keep the OCR job running in the background.
  - Windows and Linux: [Tesseract](https://github.com/tesseract-ocr/tesseract) with the language models you need (`rus`, `bel`, `ukr`, `deu`), plus the Python libraries (`pip install Pillow PyMuPDF`). On Windows, use the [UB Mannheim installer](https://github.com/UB-Mannheim/tesseract/wiki) and select the languages during setup; on Debian or Ubuntu, run `sudo apt install tesseract-ocr tesseract-ocr-rus tesseract-ocr-bel tesseract-ocr-ukr tesseract-ocr-deu`. A Python launcher replaces `caffeinate` and `nohup`: it detaches the job from Claude Code and keeps Windows awake (and Linux, if `systemd-inhibit` is available) until the job finishes. The output format, options and resume support match the macOS version.
  - Tesseract also runs on macOS (`brew install tesseract tesseract-lang`), for example for Belarusian print.
- **curl** for downloads and link checks.
- **Claude in Chrome** (optional) for databases that work only in a browser, behind a login or a viewer.

## Limitations

- On macOS, the Python versions of the scan and OCR scripts were compared with the Swift ones and produce the same pages, previews, strips and enlarged fragments, and the same text from PDF text layers. On a printed Russian book, Tesseract was about as accurate as Vision. The scripts have not been tested on Windows or Linux yet.
- Neither Vision nor Tesseract reads handwriting. Vision doesn't support Belarusian and reads Belarusian print as Russian; Tesseract has a Belarusian model.
- There are no ready scripts for individual databases. `genealogy-db-search/references/databases.md` describes how each database is queried (including the sodd.by API), its pitfalls and limits; Claude writes a script for the task and you keep it in `tools/`.
- Databases, prices and site rules change. The notes date from October–November 2026.
- Many Belarusian and Russian government sites do not open from some networks; the catalog keeps such links and marks the failed check in the status column.
- The catalog covers Belarus as a whole but is detailed only for the Mogilev region. For another region, use the `genealogy-sources-catalog` skill and its agent brief.
- On the free `gemini-3.5-flash-lite` model, Gemini CLI ran the skills' scripts but skipped the checks the skills require: it did not reread a name on an enlarged crop, attributed a call number to the wrong archive, and left an empty search result out of the search log. The larger `gemini-3-flash-preview`, tried on two skills (transcription and an archive request), read the record correctly and kept an unverified call number out of the letter, but it still claimed a reread it never did, suggested adding the person to the family tree straight away, and did not start the request log. If you use Gemini, check its work against the rules in each skill.
- The skills never send letters, pay, accept terms of service, pass captchas or log in: those steps are left to you.

## Коротко по-русски

Скиллы и агент для Claude Code для поиска предков по архивам Беларуси и России. Под Беларусь и Россию сделаны поиск по базам, запросы в архивы и каталог; расшифровка сканов, массовое распознавание и сборка каталога годятся для любой страны. В наборе: расшифровка рукописных сканов, массовое распознавание микрофильмов и больших PDF, поиск по онлайн-базам без путаницы с однофамильцами, черновики запросов в архивы и каталог интернет-источников. Каталог — 217 источников по Беларуси, подробнее всего по Могилёвской области (собран 29–31.10.2026, ссылки проверены 30.11.2026). Тексты скиллов и каталог — на русском. Работает и в GitHub Copilot CLI и других агентах, которые читают `SKILL.md`: `npx skills add ilenkov4you/claude-genealogy-skills`. Как поставить в Claude Code: скопировать нужные папки из `.claude/skills/` и файл `.claude/agents/scan-reader.md` в `.claude/` своего проекта и заполнить шаблоны `names.md` и `places.md`. Скрипты подготовки сканов и распознавания есть для macOS (Swift и Vision) и для Windows и Linux (Python и Tesseract).

## Credits

Built with Claude Code by Dmitrii Ilenkov — https://ilenkov.com

## License

- Code (everything in `scripts/` folders: `.py`, `.sh`, `.swift`) — MIT, see [LICENSE](LICENSE).
- Skills, references, the agent, the catalog and this README — Creative Commons Attribution 4.0 International (CC BY 4.0), see [LICENSE-CC-BY-4.0.md](LICENSE-CC-BY-4.0.md).
