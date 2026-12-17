# Ablasi dan LOSO yang Sebenarnya (Opsi A)

**Tanggal:** 3 Desember 2026
**Split data:** dev set (S01–S06) saja. Test set S07–S10 **tidak disentuh**.
**Skrip:** `experiments/ablation.py` (satu faktor per varian) dan `experiments/loso.py` (LOSO per varian).
**Reproduksi:** baris referensi sama persis dengan Tabel 5 di paper (A: P@5 0.733, R@5 0.667, F1@5 0.657; C: 0.833 / 0.756 / 0.750).

Tujuan: mengisi bukti yang belum ada untuk kontribusi 1 (query BPMN-aware) dan 2 (representasi berfield / BM25F),
serta menguji kesimpulan utama paper bahwa *perbedaan* dua model adalah query yang berguna.

---

## 1. Query dari diff vs. query dari seluruh model baru

Varian `query.source: new_model` membangun query dari semua elemen model baru (diff terhadap model kosong),
dengan builder dan bobot yang sama. Ini menguji klaim "the difference ... is a useful query".

| Konfigurasi | Query | P@5 | R@5 | F1@5 | R@10 | MRR | fn F1@5 |
|---|---|---|---|---|---|---|---|
| A (k1=1.5, b=0.75) | diff | 0.733 | 0.667 | **0.657** | 0.932 | 1.000 | 0.587 |
| A | seluruh model baru | 0.500 | 0.476 | 0.453 (−0.204) | 0.699 | 0.750 | 0.260 |
| C (k1=0.5, b=1.0, TC) | diff | 0.833 | 0.756 | **0.750** | 0.932 | 1.000 | 0.538 |
| C | seluruh model baru | 0.500 | 0.414 | 0.431 (−0.319) | 0.628 | 0.756 | 0.301 |

Per skenario (C, F1@5): S01 0.89→0.22, S03 0.77→0.31, S04 0.57→0.29, S05 0.67→0.50, S06 0.83→0.50, S02 tetap 0.77.

**Kesimpulan:** bukti paling kuat di seluruh eksperimen. Tanpa diff, F1@5 turun 0.20–0.32, MRR turun dari
1.000 ke ~0.75, dan efeknya muncul di 5 dari 6 skenario (bukan satu dokumen di satu skenario).

---

## 2. Bobot field (BM25F) vs. BM25 biasa

### 2a. Pada parameter yang sama (satu faktor)

| Referensi | Varian | F1@5 | ΔF1@5 | skenario berubah |
|---|---|---|---|---|
| A | BM25F (bobot field dari config) | 0.657 | | |
| A | plain BM25 (semua bobot field 1) | 0.722 | **+0.065** | S01, S05 |
| C | BM25F | 0.750 | | |
| C | plain BM25 | 0.685 | **−0.065** | S01, S06 |

Pada parameter baseline, bobot field justru **merugikan**; pada parameter hasil tuning, bobot field menguntungkan.
Perbandingan ini belum adil karena k1/b di C dipilih *dengan* bobot field aktif.

### 2b. Adil: setiap varian di-tuning sendiri dengan LOSO

`experiments/loso.py`: untuk setiap fold, (k1, b) dengan F1@5 tertinggi di 5 skenario lain dipilih, lalu dinilai
di skenario yang ditahan. Grid sama dengan paper (k1 ∈ {0.5, 0.9, 1.2, 1.5, 2.0}, b ∈ {0.3, 0.5, 0.75, 1.0}).

| Varian | LOSO F1@5 | (k1, b) terpilih di 6 fold | Tie di fold |
|---|---|---|---|
| **BM25F + role weights (usulan)** | **0.750** | 0.5, 1.0 di **semua** fold | tidak ada |
| plain BM25 (field = 1) | 0.685 | 0.5, 0.5 (1 fold); 0.9, 0.75 (5 fold) | 3–10 kombinasi |
| flat roles (role = 1) | 0.685 | 0.5, 0.5 di semua fold | 12–16 kombinasi |
| Okapi BM25 (field = 1, role = 1) | 0.685 | 0.5, 0.5 (1 fold); 0.9, 1.0 (5 fold) | 1–10 kombinasi |

**Kesimpulan:**
- Setelah masing-masing di-tuning secara adil, BM25F unggul **+0.065 F1@5** atas plain BM25, dan bobot role
  juga unggul +0.065 atas role datar. Menghapus keduanya sekaligus tetap 0.685: keuntungannya **tidak aditif**.
- Seluruh selisih berasal dari S01 dan S06 (masing-masing satu file di top 5). S02, S03, S04 tidak berubah.
- Pilihan BM25F stabil (satu kombinasi, tanpa tie, di semua fold); varian lain banyak tie, artinya grid tidak
  bisa membedakan kombinasi pada data sekecil ini.

---

## 3. Ablasi bobot role (hapus satu role)

| Role dihapus | ΔF1@5 di A | ΔF1@5 di C |
|---|---|---|
| name | +0.039 | −0.028 |
| name_old | 0 | −0.037 |
| documentation | 0 | **−0.065** |
| flow | 0 | 0 |
| flow_endpoint | +0.028 | 0 |
| lane | 0 | −0.028 |
| process | 0 | 0 |
| task_context | (tidak aktif di A) | 0 |

**Kesimpulan:** di konfigurasi akhir (C), role yang berkontribusi adalah **documentation, name_old, name, lane**.
`flow`, `process`, dan `task_context` tidak berpengaruh pada F1@5 file. Di A hampir semua role netral.
Catatan: menghapus `name` hanya −0.028 karena `name_old` dan `documentation` sering memuat kata yang sama.

---

## 4. Ablasi bobot field (hapus satu field)

| Field dihapus | ΔF1@5 di A | ΔF1@5 di C | catatan |
|---|---|---|---|
| body | −0.035 | **−0.127** | satu-satunya field yang selalu penting; MRR turun ke 0.875 |
| path | 0 | −0.037 | |
| name | **+0.065** | −0.037 | di A bobot 3.0 terlalu tinggi |
| route | 0 | −0.037 | R@10 turun di A |
| db_table | 0 | −0.028 | |
| test | 0 | −0.028 | |
| comment | 0 | 0 | |
| config | 0 | 0 | |

---

## 5. Verifikasi klaim LOSO di paper

`tune.py` **tidak** menjalankan LOSO: setiap kombinasi dinilai pada keenam skenario lalu yang rata-ratanya
tertinggi dipilih (tidak ada langkah "pilih di 5, uji di 1"). `loso.py` menjalankan LOSO yang sebenarnya.
Hasilnya **mengonfirmasi** klaim paper: k1=0.5, b=1.0 terpilih di keenam fold (tanpa tie) dan estimasi LOSO = 0.750.
Untuk varian lain, LOSO dan "terbaik di keenam skenario" **berbeda** (mis. plain BM25 0.685 vs 0.722), jadi
skor dari `tune.py` terlalu optimis untuk varian tersebut.

---

## 6. Usulan teks untuk paper (bahasa Inggris)

> *Query source.* Building the query from every element of the new model instead of the difference lowers
> file-level F1@5 from 0.750 to 0.431 and MRR from 1.000 to 0.756 in the tuned configuration, with losses in
> five of the six development scenarios; the difference between the two model versions is therefore the
> essential ingredient of the query.
>
> *Field and role weighting.* Tuned separately with LOSO, BM25F with role-weighted queries reaches F1@5 0.750,
> against 0.685 for plain BM25 (all field weights one), 0.685 with flat role weights and 0.685 for Okapi BM25.
> The gain is not additive and comes from two scenarios (S01 and S06), each by one file in the top five. With
> the untuned parameters (k1=1.5, b=0.75) the field weights lower F1@5 (0.657 vs. 0.722), so field weighting
> helps only together with strong length normalization. Among the query roles, documentation, previous name,
> name and lane contribute; flow names, process names and task context do not change the file-level result.

---

## 7. Hal yang masih perlu diputuskan tim

1. **`config/default.yaml` masih `k1: 1.5, b: 0.75`.** Paper memakai 0.5 / 1.0 sebagai konfigurasi akhir, dan
   `m2_tuned.md` menulis 0.9 / 0.5. Samakan sebelum evaluasi test set.
2. **`tune.py`** sebaiknya diganti dengan `loso.py` (atau dokumentasinya diperbaiki), karena paper menyebut LOSO.
3. **Evaluasi test set (S07–S10)** dijalankan sekali, *setelah* konfigurasi akhir dikunci.
