# JD168 · The J Trick Anniversary — video persiapan (HyperFrames)

Video menegak 1080×1920, 30 fps, ~53.7 s, disunting dengan [HyperFrames](https://hyperframes.heygen.com).

- **Hasil render:** `renders/jd168-preparation.mp4` (H.264, dimampatkan untuk git; render semula untuk master kualiti penuh)
- **Transkrip:** `TRANSCRIPT.md` (penuh + selepas suntingan)

## Struktur suntingan

| Masa | Bahagian |
| --- | --- |
| 0.0–2.7 | **Hook**: "big tournament dekat sini, Champion RM60,000" + teks RM60,000 di belakang hos |
| 2.7–37.7 | Hos bercakap (bahagian berulang / "yang mana" / "ok guys" dibuang), dengan b-roll overlay |
| 37.7–49.2 | Montaj b-roll persiapan (truss, bunting, set up) |
| 49.2–53.7 | Kad penutup: tarikh, venue, hadiah |

Teks **di belakang hos** (lapisan antara video dan cutout hos): RM60,000 · J TRICK KLANG · 26–31 DIS · BIG TOURNAMENT · LET'S GO.

## Cara ubah

Semua masa, teks dan overlay ada dalam `tools/edit.json`. Selepas ubah:

```bash
python3 tools/build.py          # jana semula index.html + compositions/
npx hyperframes@0.10.21 check   # semak
npx hyperframes@0.10.21 render -o renders/jd168-preparation.mp4
```

Fail video sumber (`assets/footage/`, `assets/broll/`) tidak disimpan dalam git kerana saiznya.
Ia dijana daripada klip `.MOV` dalam folder Drive: ditukar HDR→SDR, 1080×1920, 30 fps
(lihat `tools/prepare_media.sh`).
