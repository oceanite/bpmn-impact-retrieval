# BPMN Change Impact Retrieval: Progress Sejauh Ini

**Kelompok:** 9
**Tanggal:** 17 Desember 2026
**Status:** pipeline, website, evaluasi dev/test/struktural, dan paper sudah lengkap. Sisa pekerjaan:
Acknowledgment (nama PIC) dan satu sitasi.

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

---

## 6. Paper (Overleaf, `group9_ieee_access.tex`)

| Revisi | Status |
|---|---|
| Tidak ada kata sambung di awal kalimat | Selesai |
| Evaluasi per tahap (tabel stage-wise) | Selesai |
| Tabel research gap (5 paper + "This work" 9/9, definisi ✓ di catatan kaki) | Selesai |
| Referensi maksimal 5 tahun (22 referensi, 2021–2026, metadata lengkap) | Selesai |
| Skenario struktural S11–S20, klasifikasi struktur, bobot migrasi, status terverifikasi | Selesai |
| Hasil test set (subbagian dan tabel sendiri) | Selesai |
| Ablation per field, sinonim, analisis error | Selesai |
| Abstract (247 kata) dan Conclusion (tanpa tanda Preliminary) | Selesai |
| Acknowledgment | **TODO: butuh nama PIC** |
| Sitasi taksonomi insert/update/delete | **Butuh sumber Tabel 3.10 dari dosen (2021+)** |

Paper 10 halaman, compile tanpa error.

---

## 7. Riwayat PR

| PR | Isi |
|---|---|
| #9 | Evaluasi per tahap, ablation, LOSO, opsi `query.source`, diagram workflow |
| #10 | Klasifikasi struktur, role `condition` dan `flow_context`, skenario S11–S13 |
| #11 | Skenario S14–S19 (XOR-I, NFC, SWI, AND, NP-AND, OR), bobot file migrasi |
| #12 | `coverage.py`, alat verifikasi ground truth, Cohen's kappa |
| #13 | Penguncian `k1 = 0.5`, `b = 1.0` di config |
| #14 | Evaluasi test set sekali jalan (S07–S10) |
| #15 | Analisis minggu ke-14 (ablation field, sinonim, error) dan dokumen ini |
| #16 | Skenario S20 (NP-OR), status ground truth terverifikasi, bobot migrasi disetujui |

---

## 8. Repo

- Semua pekerjaan sudah ada di `main` (merge terakhir: PR #16, `fcdb098`); 178 test lulus.
- Branch yang sudah di-merge dan bisa dihapus: `feat/test-set-results`, `feat/scenario-np-or`.
- Branch lama lain di GitHub (`docs/gt-review`, `docs/report-outline`, `feat/task-context`,
  `feat/web-download`, `feat/web-ui-polish`) belum dicek dan sengaja tidak disentuh.
- Formulir verifikasi `docs/verification/answer_key_review.csv` berisi 62 baris S11–S20, masih kosong.

Script penting:

| Perintah | Kegunaan |
|---|---|
| `python experiments/stages.py --latex` | Tabel evaluasi per tahap dan set struktural |
| `python experiments/ablation.py --ref C` | Ablation role dan field |
| `python experiments/test_final.py` | Evaluasi test set (sudah dijalankan sekali, jangan dipakai untuk tuning) |
| `python experiments/synonyms_errors.py [dev\|struct]` | Varian sinonim dan analisis error |
| `python experiments/coverage.py --latex` | Matriks cakupan struktur dan baris ✓ |
| `python experiments/verify_answer_key.py agree` | Kesepakatan dua penilai ground truth |

---

## 9. Sisa pekerjaan

Sudah diputuskan tim (17 Des 2026): ground truth S11–S20 diverifikasi terhadap kode, dan bobot file migrasi
(×0.5) disetujui. Formulir `docs/verification/answer_key_review.csv` tidak diisi, jadi paper tidak melaporkan
angka kesepakatan antar-penilai; Threats to Validity menyebutnya terbuka.

1. **Acknowledgment** dengan nama PIC.
2. **Sitasi** untuk taksonomi insert/update/delete (sumber Tabel 3.10 dari dosen, terbit 2021+).
3. Opsional: isi formulir verifikasi agar persentase kesepakatan bisa dilaporkan; repo kedua dan baseline
   semantik sebagai future work.
