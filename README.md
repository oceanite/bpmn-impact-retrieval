# BPMN Change Impact Retrieval — Group 9

Sistem **deterministik** berbasis *information retrieval* untuk memetakan perubahan pada model proses **BPMN 2.0** ke file dan fungsi di codebase **Simple-ERP** yang paling mungkin terdampak.

Diberikan sepasang file `old.bpmn` dan `new.bpmn`, sistem mendeteksi elemen yang berubah, mengklasifikasikan struktur perubahannya, lalu menghasilkan **laporan dampak (*impact report*)** berupa daftar terurut berisi file, fungsi, skor, dan bukti (*matched terms* beserta *field* tempat ditemukan). Sistem ini **tidak** mengubah kode dan **tidak** menggunakan LLM atau *agentic AI* — seluruh metode bersifat deterministik (**BM25F**, *keyword baseline*, dan *TF-IDF*).

---

## Fitur Utama

- **Diff BPMN 2.0 semantik** — membandingkan model lama dan baru berdasarkan *element ID* (menangkap elemen *added*, *removed*, dan *modified* serta mengabaikan layout diagram).
- **Query berbasis diff & konteks** — hanya bagian yang berubah yang dijadikan query, dengan bobot berbeda per peran kata (`name`, `name_old`, `documentation`, `flow`, `flow_endpoint`, `condition`, `flow_context`, `lane`, `process`, dan `task_context`).
- **Klasifikasi struktur perubahan otomatis** — melabeli setiap perubahan dengan pola struktur `KATEGORI-JENIS` (`SEQ`, `XOR`, `AND`, `OR`, `NFC`, `SKIP`, `REDO`, `SWI`, `NP-AND`, `NP-OR` × `I`/`U`/`D`).
- **Ekstraksi kode multi-field (tree-sitter)** — mengekstrak unit kode Go dan TypeScript/TSX, migrasi SQL, spesifikasi OpenAPI, dan file konfigurasi YAML/JSON ke dalam 8 field: `path`, `name`, `route`, `db_table`, `comment`, `config`, `test`, dan `body`.
- **Peringkat BM25F vs Baseline** — mendukung `bm25` (BM25F berbobot field + bobot path), `keyword` (baseline pencarian substring), dan `tfidf` (baseline cosine similarity).
- **Antarmuka web interaktif (FastAPI)** — halaman *Mapping* (termasuk upload BPMN kustom, upload ZIP repositori lain, dan unduh laporan CSV/JSON), halaman *Evaluation* (perbandingan metrik berdampingan terhadap *ground truth*), panel *Settings*, serta JSON API.
- **Evaluasi & reproduksibilitas penuh** — 20 skenario, 131 entri *ground truth*, split `dev`/`test`/`struct`, *tie-breaking* deterministik berdasarkan `doc_id`, dan konfigurasi terpusat di `config/default.yaml`.

---

## Arsitektur / Alur Pipeline

```text
old.bpmn + new.bpmn
   │  1. parse (lxml)          → elemen dan atribut semantik BPMN
   │  2. diff                  → added / removed / modified
   │  3. klasifikasi struktur  → label otomatis (SEQ-I, XOR-U, OR-I, ...)
   │  4. query builder         → token berbobot per peran + konteks tetangga
   ▼
Simple-ERP source (atau ZIP upload)
   │  5. ekstraksi (tree-sitter) → dokumen multi-field (path, name, route,
   │                               db_table, comment, config, test, body)
   │  6. preprocessing         → split camelCase/snake_case, lowercase,
   │                             stopwords, Porter stemming
   ▼
   7. peringkat                → BM25F (+ path weight) vs Keyword vs TF-IDF
   8. impact report            → {file, function, score, evidence}
   9. evaluasi (opsional)      → P@k, R@k, F1@k, MRR, FPR, latency
```

Website (`web/app.py`) dan seluruh skrip di `experiments/` memanggil satu entry point yang sama yaitu [`src/impact_retrieval/pipeline.py`](src/impact_retrieval/pipeline.py).

---

## Struktur Repositori

| Path | Isi |
|---|---|
| `config/default.yaml` | Seluruh parameter sistem (`k1`, `b`, `top_k`, bobot field/role/path, stopwords, split, batas upload) |
| `data/target_repo/` | Clone repositori Simple-ERP (**di-gitignore**, tidak di-commit) |
| `data/bpmn/scenarios/<ID>/` | `old.bpmn`, `new.bpmn`, dan `scenario.md` untuk 20 skenario (`S01`–`S20`) |
| `data/bpmn/real/` | Pasangan BPMN asli dari histori git Simple-ERP (untuk demo upload, tanpa *ground truth*) |
| `data/ground_truth/` | `ground_truth.csv` (`scenario_id,file_path,function`), aturan inklusi (`README.md`), dan `REVIEW_LOG.md` |
| `src/impact_retrieval/bpmn/` | Parser XML BPMN aman, *diff*, dan klasifikasi struktur (`structure.py`) |
| `src/impact_retrieval/query/` | Konversi *diff* BPMN menjadi query berbobot per peran |
| `src/impact_retrieval/code/` | Ekstraktor codebase berbasis tree-sitter (`extractor.py`) dan ekstraksi ZIP aman (`archive.py`) |
| `src/impact_retrieval/preprocessing/` | Tokenisasi, pemecahan *identifier*, *stopword removal*, dan *stemming* |
| `src/impact_retrieval/retrieval/` | Implementasi `bm25`, `keyword`, dan `tfidf` dengan antarmuka seragam `search(query, k)` |
| `src/impact_retrieval/evaluation/` | Metrik (`P@k`, `R@k`, `F1@k`, `MRR`, `FPR`, latensi), *runner*, dan *inter-rater agreement* |
| `src/impact_retrieval/pipeline.py` | Entry point utama (digunakan CLI, web, dan eksperimen) |
| `web/` | Aplikasi web FastAPI beserta template Jinja2 |
| `experiments/` | Skrip evaluasi, *ablation*, LOSO tuning, cakupan struktur, dan verifikasi kunci jawaban |
| `tests/` | Unit test dan *fixture* kecil (`tests/fixtures/`) |
| `docs/` | Arsitektur, progres, laporan hasil evaluasi, outline paper, dan panduan tim |

---

## Prasyarat & Instalasi

### Prasyarat

- **Python** `>= 3.10`
- **Git**
- Koneksi internet saat instalasi dependensi dan *clone* target codebase

### 1. Clone repositori

```bash
git clone https://github.com/oceanite/bpmn-impact-retrieval.git
cd bpmn-impact-retrieval
```

### 2. Buat *virtual environment* & pasang dependensi

```bash
python -m venv .venv
```

Aktifkan *virtual environment*:

- **macOS / Linux:**
  ```bash
  source .venv/bin/activate
  ```
- **Windows (PowerShell / CMD):**
  ```bat
  .venv\Scripts\activate
  ```

Lalu pasang seluruh dependensi dan paket `impact_retrieval` dalam mode *editable*:

```bash
pip install -r requirements.txt
pip install -e .
```

> **Catatan:** Pada Linux, jika `python` tidak tersedia, gunakan `python3`.

### 3. Clone codebase target (Simple-ERP)

Repositori Simple-ERP tidak disimpan di dalam repo ini dan harus di-clone ke `data/target_repo`:

```bash
git clone https://github.com/AbimanyuDA/Simple-ERP.git data/target_repo
```

Untuk reproduksi angka evaluasi yang identik dengan *ground truth*, *checkout* commit Simple-ERP yang digunakan saat verifikasi:

```bash
git -C data/target_repo checkout c76a313
```

Bagian Simple-ERP yang diindeks:

| Path di Simple-ERP | Isi |
|---|---|
| `backend/internal/<module>/` | Kode domain Go (`auth`, `finance`, `inventory`, `masterdata`, `purchasing`, `reporting`, `sales`, `platform`) |
| `backend/migrations/` | Migrasi SQL (tabel database) |
| `backend/test/` | Test integrasi Go |
| `frontend/app/`, `frontend/features/` | Halaman dan modul fitur Next.js (TS/TSX) |
| `api/openapi.yaml` | Definisi route API OpenAPI |
| `docs/` | Model BPMN milik Simple-ERP — **dikecualikan dari indeks** agar query tidak bocor ke korpus |

---

## Cara Menjalankan

Pastikan *virtual environment* sudah aktif dan perintah dijalankan dari root repositori `bpmn-impact-retrieval/`.

### 1. Menjalankan Website (FastAPI)

```bash
uvicorn web.app:app --reload
```

Buka di browser: **http://127.0.0.1:8000**

Halaman dan endpoint yang tersedia:

| Route | Fungsi |
|---|---|
| `GET/POST /` | **Halaman Mapping** — pilih skenario `S01`–`S20` atau unggah sepasang file `old.bpmn` & `new.bpmn`, pilih metode (`bm25` / `keyword` / `tfidf`), lihat perubahan terdeteksi dan hasil peringkat beserta buktinya. Mendukung unggah **ZIP codebase lain** (`.go`, `.ts`, `.tsx`, `.sql`, `.yaml`, `.yml`, `.json`). |
| `POST /download/json` | Unduh hasil *impact report* sebagai `impact_report.json`. |
| `POST /download/csv` | Unduh hasil *impact report* sebagai `impact_report.csv`. |
| `GET /evaluation` | **Halaman Evaluation** — bandingkan BM25 vs baseline terhadap *ground truth* (`TP`/`FP`/`FN`, `Precision@k`, `Recall@k`, `F1@k`, `MRR`, `FPR`, latensi). Mendukung parameter `?k=5&level=file|function&split=dev|test|struct|all` dan panel **Settings** (`k1`, `b`, `top_k`, bobot field). |
| `GET /api/scenarios/{scenario_id}` | JSON API untuk menjalankan satu skenario (contoh: `?method=bm25&k=10`). |
| `GET /api/evaluation` | JSON API untuk ringkasan metrik evaluasi (contoh: `?level=file&split=dev`). |

> Untuk mencoba demo unggah model BPMN asli (tanpa *ground truth*), gunakan pasangan file di [`data/bpmn/real/`](data/bpmn/real/).

### 2. Menjalankan lewat CLI

```bash
# Jalankan skenario bawaan dengan metode default (bm25)
python -m impact_retrieval.pipeline S03

# Pilih metode dan jumlah hasil teratas (top-k)
python -m impact_retrieval.pipeline S03 --method keyword -k 20

# Bandingkan dua file BPMN kustom dengan output JSON
python -m impact_retrieval.pipeline path/to/old.bpmn path/to/new.bpmn --json
```

### 3. Menjalankan Unit Test

```bash
pytest
```

Unit test menggunakan *fixture* kecil di `tests/fixtures/`, sehingga dapat berjalan tanpa bergantung pada perubahan di `data/target_repo/`.

### 4. Menjalankan Skrip Eksperimen & Evaluasi

| Perintah | Kegunaan |
|---|---|
| `python experiments/run_eval.py` | Evaluasi `bm25` vs `keyword` vs `tfidf` pada split default (`dev`: S01–S06); menyimpan detail ke `experiments/results/metrics.csv` |
| `python experiments/run_eval.py --split struct --level function` | Evaluasi pada split tertentu (`dev`, `test`, `struct`, `all`) dan level (`file`, `function`, `both`) |
| `python experiments/stages.py --latex` | Evaluasi bertahap kumulatif di `dev` dan hasil per kategori di `struct` |
| `python experiments/ablation.py --ref C` | *Ablation study* satu faktor (role query & field indeks) di `dev` |
| `python experiments/tune.py` | Grid-search *Leave-One-Scenario-Out* (LOSO) untuk parameter `k1` dan `b` di `dev` |
| `python experiments/coverage.py --latex` | Matriks cakupan struktur perubahan otomatis (`SEQ`–`NP-OR` × `I`/`U`/`D`) |
| `python experiments/synonyms_errors.py dev` | Analisis varian kamus sinonim serta *false positive* / *false negative* (`dev` atau `struct`) |
| `python experiments/verify_answer_key.py agree` | Mengukur kesepakatan antar penilai (*Cohen's kappa*) untuk tinjauan *ground truth* |
| `python experiments/build_scenarios.py` | Meregenerasi skenario di `data/bpmn/scenarios/` |
| `python experiments/test_final.py` | Evaluasi final pada **frozen test set** `S07`–`S10` (sudah dijalankan sekali; **jangan** dipakai untuk tuning) |

---

## Dataset & Skenario Evaluasi

Total terdapat **20 skenario** dengan **131 baris *ground truth*** pada [`data/ground_truth/ground_truth.csv`](data/ground_truth/ground_truth.csv):

| Split | Skenario | Baris Ground Truth | Peran |
|---|---|---|---|
| `dev` | `S01`–`S06` | 50 | Pengembangan, *ablation*, dan LOSO tuning |
| `test` | `S07`–`S10` | 19 | Dibekukan sejak 4 Nov 2026; dievaluasi sekali secara final (17 Des 2026) |
| `struct` | `S11`–`S20` | 62 | Cakupan kategori perubahan struktur; tidak dipakai untuk tuning |

Setiap perubahan BPMN diberi label otomatis oleh [`src/impact_retrieval/bpmn/structure.py`](src/impact_retrieval/bpmn/structure.py) dengan format `KATEGORI-JENIS`:

- **Jenis:** `I` (*Insert*), `U` (*Update*), `D` (*Delete*).
- **Kategori:** `SEQ`, `XOR`, `AND`, `OR`, `NFC`, `SKIP`, `REDO`, `SWI`, `NP-AND`, dan `NP-OR` — seluruh 9 kolom kategori perubahan (dengan `NP-AND` dan `NP-OR` dalam kategori `NP`) sudah tercakup.

Detail aturan inklusi dan pengecualian *ground truth* ada di [`data/ground_truth/README.md`](data/ground_truth/README.md).

---

## Konfigurasi (`config/default.yaml`)

Semua parameter yang dapat diubah berada di [`config/default.yaml`](config/default.yaml):

| Kelompok | Parameter Kunci | Nilai Default |
|---|---|---|
| BM25F | `k1`, `b`, `top_k` | `0.5`, `1.0`, `10` (dikunci dari LOSO di `dev`) |
| Bobot field | `name`, `path`, `route`, `db_table`, `test`, `comment`, `config`, `body` | `3.0`, `2.0`, `2.0`, `2.0`, `2.0`, `1.0`, `1.0`, `1.0` |
| Bobot path | `backend/migrations/*` | `0.5` (meredam file migrasi SQL lama) |
| Bobot role query | `name`/`name_old`, `documentation`, `flow`/`flow_endpoint`/`condition`/`flow_context`/`task_context`, `lane`, `process` | `1.0`, `0.5`, `0.3`, `0.2`, `0.1` |
| Preprocessing | `split_identifiers`, `lowercase`, `remove_stopwords`, `stemming` | `true`, `true`, `true`, `porter` |
| Kamus opsional | `use_synonyms`, `use_translation` (ID → EN) | `false`, `false` |
| Batas upload web | `max_bpmn_mb`, `max_zip_mb`, `max_unzipped_mb`, `max_files` | `5 MB`, `50 MB`, `200 MB`, `20000` file |

---

## Ringkasan Hasil Evaluasi

Metrik utama **F1@5 (level file)** dengan konfigurasi final di [`config/default.yaml`](config/default.yaml):

| Metode | Dev (`S01`–`S06`) | Test (`S07`–`S10`) | Struktural (`S11`–`S20`) |
|---|---:|---:|---:|
| Keyword baseline | 0.476 | 0.369 | 0.385 |
| TF-IDF baseline | 0.606 | 0.462 | 0.323 |
| Okapi BM25 | 0.696 | **0.581** | — |
| **Proposed (BM25F + path weight)** | **0.750** | 0.549 | 0.460 |
| Query seluruh model baru (tanpa diff) | 0.456 | 0.278 | **0.506** |

Catatan singkat:

- Pada level file, metode usulan mengungguli *keyword* dan *TF-IDF* di ketiga split. Di *frozen test set*, Okapi BM25 polos sedikit lebih tinggi pada level file (`0.581` vs `0.549`), sementara pada **level fungsi** metode usulan terbaik (`F1@5 = 0.468`, dibanding Okapi `0.429` dan *keyword* `0.199`).
- Menggunakan *diff* sebagai query jauh lebih kuat daripada seluruh model pada `dev` dan `test`.
- Pada `dev`, `MRR` level file mencapai `1.000` dan `Recall@10` mencapai `0.955`.

Rincian lengkap tersedia di:

- [`docs/PROGRESS.md`](docs/PROGRESS.md) — ringkasan progres, label struktur, dan hasil terbaru
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — rancangan arsitektur dan detail modul
- [`docs/results/test_final.md`](docs/results/test_final.md) — hasil final *frozen test set* (`S07`–`S10`)
- [`docs/results/ablation.md`](docs/results/ablation.md) — hasil *ablation study*
- [`docs/results/week14.md`](docs/results/week14.md) — *per-field ablation*, analisis kamus sinonim, dan analisis error

---

## Konvensi Pengembangan

- Semua metode retrieval mengimplementasikan antarmuka `search(query, k) -> results`.
- Lapisan web selalu memanggil `pipeline.py` dan tidak menduplikasi logika retrieval.
- Parameter disimpan di `config/default.yaml`, tidak di-*hardcode*.
- Input yang sama selalu menghasilkan peringkat yang sama (*tie-breaking* deterministik berdasarkan `doc_id`).
- Parser, diff, preprocessing, struktur, ekstraktor, web, dan metrik diuji dengan unit test berbasis *fixture*.
