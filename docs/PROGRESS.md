# BPMN Change Impact Retrieval: Progress Sejauh Ini

---

## 1. Ringkasan

Sistem memetakan perubahan model BPMN ke file dan fungsi Simple-ERP yang kemungkinan terdampak. Hasilnya
berupa ranking beserta bukti (kata yang cocok dan field tempatnya). Metodenya deterministik (BM25F), tanpa LLM.

Kebaruan project ini ada di cara merumuskan masalahnya, bukan di algoritma:

1. **Query dari diff BPMN.** Hanya bagian yang berubah yang dijadikan query, dengan bobot per peran kata:
   nama task, nama lama, dokumentasi, kondisi gateway, task tetangga, dan seterusnya.
2. **Kode sebagai dokumen multi-field.** Nama, path, route API, tabel DB, test, komentar, config, dan isi
   fungsi diberi bobot berbeda.
3. **Klasifikasi struktur perubahan otomatis.** Setiap perubahan diberi label SEQ, XOR, AND, OR, NFC, SKIP,
   REDO, SWI, atau NP beserta jenis I/U/D, sehingga hasil bisa dilaporkan per kategori.
4. **Benchmark yang bisa diperiksa ulang.** 20 skenario, 131 entri ground truth, split dev/test/struktural,
   pemilihan parameter dengan LOSO, dan test set yang hanya dijalankan sekali.

---

## 2. Alur sistem

```
old.bpmn + new.bpmn
  1. parse (lxml)            -> elemen dan atributnya
  2. diff                    -> added / removed / modified
  3. klasifikasi struktur    -> label SEQ-I, XOR-U, OR-I, ...
  4. query builder           -> kata berbobot per peran
                                          kode Simple-ERP
                                            5. ekstraksi (tree-sitter) -> 724 dokumen / 175 file
  6. preprocessing (sama untuk query dan dokumen)
  7. BM25F + bobot path      -> skor tiap dokumen
  8. laporan                 -> file, fungsi, skor, bukti
  9. evaluasi vs ground truth -> P/R/F1@k, MRR, FPR (file dan fungsi)
```

Website (`web/app.py`) dan semua script eksperimen memanggil `pipeline.py` yang sama. Diagram lengkap ada di
`docs/diagrams/workflow.drawio`.

---

## 3. Konfigurasi final (dikunci di `config/default.yaml`)

| Parameter | Nilai | Dasar |
|---|---|---|
| `k1`, `b` | 0.5, 1.0 | Grid search LOSO di dev; nilai yang sama terpilih di semua 6 fold |
| Bobot field | lihat config | Body paling penting (ablation) |
| Bobot role query | name 1.0, konteks 0.3, dst. | `condition` dan `flow_context` ditambahkan untuk perubahan alur |
| Bobot path | `backend/migrations/*` × 0.5 | File migrasi lama tidak pernah menjadi jawaban |
| Kamus sinonim / ID→EN | mati | Tidak mengubah top-5 di dev maupun set struktural |

---

## 4. Data

| Split | Skenario | Entri ground truth | Status |
|---|---|---|---|
| Dev | S01–S06 | 50 | Ditinjau dua kali; dipakai untuk semua eksperimen dan tuning |
| Test | S07–S10 | 19 | Dibekukan 4 Nov 2026; dijalankan final sekali pada 17 Des 2026 |
| Struktural | S11–S20 | 62 | Diverifikasi tim terhadap kode (17 Des 2026, tanpa angka kesepakatan); tidak dipakai untuk tuning |

Cakupan struktur (dari classifier, `python experiments/coverage.py`):

| Kategori | I | U | D |
|---|---|---|---|
| SEQ | S06, S16 | S01, S02, S03, S05, S10, S12, S13, S16 | S02 |
| XOR | S14, S16 | S04, S07, S09, S10 | S03 |
| AND | - | S17 | - |
| OR | S19 | S19 | - |
| NFC | - | S15 | - |
| SKIP | - | S11 | S12 |
| REDO | - | S08, S15 | S13 |
| SWI | S16 | - | - |
| NP-AND | - | S18 | - |
| NP-OR | S20 | S20 | - |

Semua 9 kolom di tabel research gap tercentang, dan setiap kategori punya minimal satu skenario. S17–S20 memasukkan
gateway paralel/inklusif sebagai bagian dari perubahan bisnis, karena model asli Simple-ERP hanya memakai XOR.

---

### Label jenis perubahan struktur

Setiap perubahan di BPMN diberi label otomatis oleh sistem (`src/impact_retrieval/bpmn/structure.py`) dengan
membaca bentuk alur di sekitarnya. Labelnya selalu `KATEGORI-JENIS`. Label ini **tidak dipakai untuk mencari**;
gunanya untuk melaporkan hasil per jenis perubahan (Table 8 dan 9) dan sebagai bukti tanda ✓ di Table 1.

**Jenis: apa yang dilakukan terhadap aktivitasnya**

| Kode | Arti |
|---|---|
| I | Insert: aktivitas **ditambah** |
| U | Update: aktivitas **diubah** (nama, dokumentasi, pelaku, kondisi, dan sebagainya) |
| D | Delete: aktivitas **dihapus** |

**Kategori: di bagian alur mana perubahan terjadi** (mengikuti tabel jenis perubahan dari dosen)

| Kategori | Arti sederhana | Contoh di data kita |
|---|---|---|
| SEQ | Alur lurus biasa, langkah demi langkah | S06: langkah persetujuan disisipkan (SEQ-I) |
| XOR | Cabang **pilihan**: hanya satu jalan yang diambil | S03: langkah konfirmasi di cabang pilihan dihapus (XOR-D) |
| AND | Cabang **paralel**: semua jalan dikerjakan bersamaan | S17: invoice supplier dicatat paralel dengan penerimaan barang (AND-U) |
| OR | Cabang **inklusif**: satu atau lebih jalan boleh diambil | S19: barang diterima dan/atau dikembalikan (OR-I) |
| NFC | Pilihan yang **bergantung pada pilihan sebelumnya** (non-free choice) | S15: kirim sebagian hanya kalau customer tadi setuju backorder (NFC-U) |
| SKIP | Cabang yang **bisa dilewati** | S12: jalur untuk melewati pencatatan stok dihapus (SKIP-D) |
| REDO | Jalur yang **kembali ke langkah sebelumnya** (loop) | S13: putaran pembayaran sebagian dihapus (REDO-D) |
| SWI | **Lompatan** dari satu cabang ke cabang lain (switch) | S16: undangan untuk email terdaftar dialihkan ke cabang reset password (SWI-I) |
| NP-AND | Gateway paralel yang **langsung menempel** pada gateway pilihan | S18: setelah disetujui, konfirmasi dan pengiriman langsung paralel (NP-AND-U) |
| NP-OR | Gateway inklusif yang **langsung menempel** pada gateway pilihan | S20: setelah ada selisih stok, catat penambahan dan/atau pengurangan (NP-OR-I/U) |

NP singkatan dari *invisible non-prime task*: dua gateway menempel tanpa aktivitas di antaranya.

**Berapa banyak labelnya?** 10 kategori × 3 jenis = **30 kemungkinan label**. Dari 30 itu, **18 sudah punya
skenario** (lihat matriks cakupan di atas). Yang belum ada (12): AND-I, AND-D, OR-D, NFC-I, NFC-D, SKIP-I,
REDO-I, SWI-U, SWI-D, NP-AND-I, NP-AND-D, NP-OR-D. Setiap **kategori** sudah punya minimal satu skenario,
karena itu baris "This work" di Table 1 tercentang 9/9 (NP-AND dan NP-OR digabung dalam satu kolom NP).

**Catatan**
- Satu skenario bisa mendapat lebih dari satu label kalau perubahannya lebih dari satu. Contoh: S16 mendapat
  SWI-I, XOR-I, SEQ-I, dan SEQ-U. Di Table 4 hanya label utamanya yang ditulis.
- Daftar lengkap skenario per label: `python experiments/coverage.py`.

### Cara membaca Table 4 di paper ("Change Scenarios, Structural Change Category and Answer-Key Size")

Table 4 adalah **daftar soal ujian** untuk sistem. Setiap baris adalah satu skenario: satu pasangan model BPMN
lama dan baru yang menggambarkan satu perubahan proses bisnis. Untuk setiap skenario, tim sudah menentukan
lebih dulu file dan fungsi Simple-ERP mana yang harus diubah. Itulah kunci jawabannya. Sistem lalu diminta
menebak file dan fungsi itu hanya dari dua model BPMN, dan tebakannya dicocokkan dengan kunci jawaban.

**Arti tiap kolom**

| Kolom | Artinya | Contoh |
|---|---|---|
| ID | Nomor skenario | S06 |
| Change | Perubahan proses bisnis dalam satu kalimat | "Approve goods receipt before posting": penerimaan barang harus disetujui dulu sebelum masuk stok |
| Process | Model BPMN yang diubah | P2P = procure-to-pay (pembelian), O2C = order-to-cash (penjualan), INV = penyesuaian stok, ACC = siklus akun pengguna |
| Structure | Jenis perubahan struktur, diberi otomatis oleh classifier | SEQ-I = task disisipkan di alur berurutan |
| Rows | Jumlah entri kunci jawaban, yaitu pasangan (file, fungsi) yang harus diubah | 10 = ada 10 fungsi/file di Simple-ERP yang terdampak |

**Cara membaca kolom Structure.** Labelnya selalu `KATEGORI-JENIS`:

- **Kategori** = di bagian alur mana perubahan terjadi (SEQ, XOR, AND, OR, NFC, SKIP, REDO, SWI, NP-AND,
  NP-OR). Arti tiap kategori ada di subbagian "Label jenis perubahan struktur" di atas.
- **Jenis** = I (ditambah), U (diubah), atau D (dihapus).

Contoh: **XOR-D** di S03 berarti sebuah aktivitas di cabang pilihan dihapus (langkah konfirmasi sales order).
**REDO-D** di S13 berarti jalur loop dihapus (pembayaran sebagian tidak boleh lagi, jadi tidak ada putaran
kembali ke "tunggu pembayaran"). Kalau satu skenario punya lebih dari satu perubahan, labelnya bisa ganda,
misalnya S10 **SEQ/XOR-U**.

**Tiga kelompok baris (dipisahkan garis di tabel)**

| Baris | Kelompok | Gunanya |
|---|---|---|
| S01–S06 | Development set (50 entri) | Dipakai untuk semua eksperimen dan memilih parameter |
| S07–S10 | Test set (19 entri) | Dibekukan sejak awal, dijalankan sekali di akhir untuk mengukur hasil yang jujur |
| S11–S20 | Set struktural (62 entri) | Ditambahkan supaya setiap kategori struktur punya minimal satu skenario; tidak dipakai untuk tuning |

**Hubungan dengan tabel lain**

- Kolom Structure di Table 4 adalah bukti untuk tanda ✓ di baris "This work" pada **Table 1**: sebuah kolom
  hanya dicentang kalau ada skenario dengan kategori itu di Table 4.
- **Table 8** merata-ratakan hasil per kategori untuk skenario dev (S01–S06).
- **Table 9** menampilkan hasil tiap skenario S11–S20.
- **Table 10** menampilkan hasil test set S07–S10.
- Kolom Rows menentukan batas nilai yang mungkin. Contohnya S12 hanya punya 2 entri di satu file, jadi di
  top-5 paling banyak 1 dari 5 hasil yang benar, dan F1@5 level file paling tinggi 0.333.

## 5. Hasil utama (F1@5, level file)

| Metode | Dev (S01–S06) | Test (S07–S10) | Struktural (S11–S20) |
|---|---|---|---|
| Keyword | 0.476 | 0.369 | 0.385 |
| TF-IDF | 0.606 | 0.462 | 0.323 |
| Okapi BM25 | 0.696 | **0.581** | - |
| **Proposed** | **0.750** | 0.549 | 0.460 |
| Query seluruh model | 0.456 | 0.278 | **0.506** |

Level fungsi, test set: proposed 0.468 (terbaik, sama dengan BM25F), Okapi 0.429, keyword 0.199.

Cara membaca hasil ini:
- Rata-rata metode kita di atas keyword dan TF-IDF di ketiga split. Per skenario tidak selalu: S20 sama
  dengan keyword (0.250).
- Query dari diff adalah kontribusi paling kuat: tanpa diff, F1@5 turun hampir separuh di dev dan test.
- Di test set, Okapi BM25 polos sedikit lebih tinggi di level file. Bobot field dan parameter hasil tuning
  sebagian terlalu menyesuaikan diri dengan 6 skenario dev.
- MRR level file 1.000 di dev, tetapi 0.562 di test. S09 paling sulit untuk semua metode.
- Di set struktural, query diff kuat untuk perubahan yang menamai task baru (S14 0.40, S19 0.80) dan lemah
  untuk perubahan yang hanya mengubah alur. S20 (NP-OR) hanya 0.250, sama dengan keyword.

Rincian: `docs/results/ablation.md`, `docs/results/test_final.md`, `docs/results/week14.md`.

### Ablation dan analisis error (dev)
- **Field:** menghapus body menurunkan F1@5 0.750 → 0.622 (3 skenario berubah). Path, name, route, dan tabel
  DB masing-masing berpengaruh di 1 skenario. Comment, config, dan test tidak berpengaruh.
- **Error:** 5 false positive dan 11 false negative. 9 dari 11 FN berada di peringkat 6–10 (R@10 = 0.955);
  2 FN karena istilah berbeda (`config.go` S05, `types.ts` S03). Semua FP masuk akal: 4 file test dan 1 file
  tetangga di modul yang sama.
- **Catatan:** baris E lama di tabel ablation paper (sinonim menurunkan F1 ke 0.722) tidak bisa direproduksi
  dengan pipeline sekarang. Tabel sudah diperbarui dan diberi catatan.


## Script penting:

| Perintah | Kegunaan |
|---|---|
| `python experiments/stages.py --latex` | Tabel evaluasi per tahap dan set struktural |
| `python experiments/ablation.py --ref C` | Ablation role dan field |
| `python experiments/test_final.py` | Evaluasi test set (sudah dijalankan sekali, jangan dipakai untuk tuning) |
| `python experiments/synonyms_errors.py [dev\|struct]` | Varian sinonim dan analisis error |
| `python experiments/coverage.py --latex` | Matriks cakupan struktur dan baris ✓ |
| `python experiments/verify_answer_key.py agree` | Kesepakatan dua penilai ground truth |


