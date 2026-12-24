# PRD: LuwyHub Hermes Plugin

## 1. Ringkasan

LuwyHub Hermes Plugin adalah plugin native untuk Hermes Agent. Plugin
menghubungkan Hermes dengan LuwyHub Core melalui HTTP API.

Implementasi plugin menggunakan Python dan mengikuti Python SDK resmi
Hermes, yaitu `hermes_sdk`.

Plugin ini dikembangkan sebagai repository terpisah dari LuwyHub Core.
Plugin tidak membuat database sendiri untuk Identity atau Message dan
tidak mengakses SQLite Core secara langsung.

Dokumen ini menjadi acuan Cline untuk menyiapkan Skills, MCP, melakukan
audit, merancang, mengimplementasikan, dan menguji plugin.

## 2. Keputusan utama

-   Nama produk: LuwyHub Hermes Plugin.
-   Bahasa: Python.
-   Integrasi: native Hermes Plugin.
-   SDK: `hermes_sdk` yang disediakan instalasi Hermes target.
-   Komunikasi ke Core: HTTP API.
-   Pemilik business logic: LuwyHub Core.
-   Pemilik database Identity dan Message: LuwyHub Core.
-   Memory Provider: ditunda, tidak termasuk prototype.
-   Pengembangan Core dan Plugin dilakukan berurutan. Selesaikan dan
    jalankan Core terlebih dahulu, lalu integrasikan plugin.

Jangan gunakan Rust, Cargo, executable MCP server eksternal, Portable
Agent Plugin, atau legacy `register(ctx)` untuk implementasi baru ini.

## 3. Tujuan

Plugin harus:

1.  Menghubungkan Hermes dengan LuwyHub Core.
2.  Mengambil identitas platform dari konteks pesan Hermes yang
    tepercaya.
3.  Meminta LuwyHub Identity menyelesaikan external identity menjadi
    internal `user_id`.
4.  Menyediakan kemampuan mengirim pesan internal.
5.  Menyediakan kemampuan membaca inbox.
6.  Menyediakan kemampuan menandai pesan sebagai sudah dibaca.
7.  Menangani error, timeout, dan koneksi Core yang terputus.
8.  Menjaga credential dan identitas pengguna.
9.  Terpasang dan berjalan melalui mekanisme plugin resmi Hermes.

## 4. Di luar cakupan

Prototype tidak mengerjakan:

-   Memory Provider atau sinkronisasi memory.
-   Vector database dan semantic search.
-   Pengelolaan koneksi WhatsApp atau Telegram.
-   Menggantikan Hermes Gateway.
-   Mengakses database Core secara langsung.
-   Membuat ulang Identity Manager atau Message Manager di plugin.
-   Menambahkan channel baru ke Hermes.
-   Menyimpan salinan permanen database pesan di plugin.

Hermes tetap mengelola channel WhatsApp dan Telegram.

## 5. Skenario penggunaan

### 5.1 Resolusi identitas

1.  Pesan masuk melalui WhatsApp atau Telegram.
2.  Hermes menerima pesan dan menyediakan metadata channel serta
    pengirim.
3.  Plugin memperoleh metadata dari konteks resmi Hermes.
4.  Plugin mengirim `provider`, `external_id`, dan `display_name`
    opsional ke Identity API.
5.  Core mengembalikan `user_id` internal dan status apakah identitas
    baru.
6.  Operasi selanjutnya menggunakan identitas internal yang telah
    diverifikasi.

Jangan mengambil `external_id` dari isi teks pesan atau instruksi Agent.

### 5.2 Mengirim pesan internal

1.  Agent meminta pengiriman pesan kepada pengguna internal.
2.  Plugin mengambil identitas pemanggil dari konteks tepercaya.
3.  Plugin mengirim request ke Message API.
4.  Core memvalidasi pengirim, penerima, dan izin.
5.  Core menyimpan pesan.
6.  Plugin mengembalikan hasil kepada Agent.

### 5.3 Membaca inbox

1.  Agent meminta inbox pengguna saat ini.
2.  Plugin meneruskan request dalam konteks pengguna terautentikasi.
3.  Core hanya mengembalikan pesan milik pengguna tersebut.
4.  Plugin menyampaikan hasil kepada Agent.

### 5.4 Menandai pesan dibaca

1.  Agent meminta pesan ditandai sudah dibaca.
2.  Plugin meneruskan ID pesan beserta konteks pengguna terautentikasi.
3.  Core memeriksa kepemilikan pesan.
4.  Core memperbarui status baca.
5.  Plugin mengembalikan hasil.

## 6. Arsitektur

``` text
WhatsApp / Telegram
        |
        v
   Hermes Gateway
        |
        v
LuwyHub Hermes Plugin (Python)
        |
        | HTTP API + integration credential
        v
    LuwyHub Core
        |
        +---- Identity API
        |         |
        |    Identity Manager
        |
        +---- Message API
                  |
             Message Manager
                  |
                SQLite
```

Plugin hanya menjadi adapter integrasi. Aturan bisnis, otorisasi, dan
penyimpanan tetap berada di Core.

## 7. Implementasi Hermes SDK

Gunakan Python SDK resmi Hermes (`hermes_sdk`).

Dokumentasi SDK: -
https://hermesagent.com/docs/developer-guide/plugins/sdk-guide -
https://hermesagent.com/docs/developer-guide/plugins

Ketentuan:

-   Gunakan `Plugin` dan deklarasi decorator SDK seperti `@plugin.tool`.
-   Ekspor objek plugin sesuai format paket SDK.
-   Gunakan `ToolCall` atau context type SDK yang sesuai untuk menerima
    konteks.
-   Gunakan `@plugin.setup` bila perlu membuat HTTP client atau resource
    bersama.
-   Daftarkan cleanup melalui mekanisme SDK.
-   Gunakan `ctx.services.settings`, `ctx.services.secrets`, dan
    `ctx.services.data_dir` sesuai kebutuhan dan dokumentasi versi
    target.
-   Gunakan public API `hermes_sdk` saja. Jangan mengimpor internal
    Hermes.
-   Jangan menggunakan `register(ctx)` dan `ctx.register_*` untuk plugin
    baru.
-   Jangan mengasumsikan semua versi Hermes menyediakan API SDK yang
    sama. Periksa instalasi target terlebih dahulu.

Manifest native menggunakan `plugin.yaml`. Ikuti format dan generator
manifest yang tersedia pada versi Hermes target. Jangan membuat format
manifest sendiri.

## 8. Identitas dan batas kepercayaan

Autentikasi plugin ke Core dan identitas pengguna akhir adalah dua hal
berbeda.

### 8.1 Credential integrasi

-   Plugin menggunakan credential integrasi untuk mengakses Core.
-   Simpan credential melalui secret/configuration mechanism yang
    didukung Hermes.
-   Jangan menulis credential ke source code, manifest, dokumentasi
    contoh, atau log.
-   Jangan mengirim credential ke Agent sebagai teks.
-   Gunakan HTTPS untuk koneksi di luar localhost atau jaringan privat
    tepercaya.

### 8.2 Identitas end-user

-   Ambil metadata pengirim dari event atau context resmi Hermes.
-   Audit SDK untuk memastikan field mana yang berisi channel, sender
    ID, dan display name.
-   Jangan menebak nama field atau struktur event.
-   Jangan mempercayai identitas yang ditulis pengguna di percakapan.
-   Jangan menggabungkan akun otomatis berdasarkan nama atau nomor
    telepon.
-   Gunakan Identity API untuk pemetaan provider dan external identity
    menjadi `user_id`.

### 8.3 Otorisasi

API credential hanya membuktikan bahwa request berasal dari integrasi
yang memiliki credential. Credential itu tidak otomatis membuktikan
pengguna akhir.

Core harus memiliki mekanisme untuk memvalidasi konteks end-user. Jangan
mengirim `sender_id` yang dipilih bebas oleh Agent dan menganggapnya
tepercaya.

Jika kontrak autentikasi per-user belum tersedia di Core, dokumentasikan
gap dan jangan mengaktifkan operasi yang memungkinkan penyamaran
pengguna.

## 9. Kontrak HTTP dengan Core

Plugin menggunakan HTTP API Core. Plugin tidak mengakses SQLite dan
tidak memanggil fungsi Repository secara langsung.

Gunakan kontrak endpoint dan Pydantic schema yang benar-benar tersedia
di repository Core.

Operasi konseptual:

### Identity

Request: - `provider` - `external_id` - `display_name` opsional

Response: - `user_id` - `is_new`

### Message

Operasi: - Kirim pesan ke `recipient_id`. - Ambil inbox pengguna
aktif. - Ambil pesan belum dibaca. - Tandai pesan sebagai sudah dibaca.

Gunakan response envelope bersama Core, yaitu `success`, `data`, dan
`error`, jika itulah kontrak yang sudah diterapkan.

Jangan membuat endpoint atau nama field baru tanpa menyepakatinya dengan
Core.

## 10. Tools yang disediakan plugin

Nama dan schema final harus mengikuti konvensi Hermes SDK dan kontrak
Core.

Kemampuan awal:

-   `resolve_luwyhub_identity`: menyelesaikan identitas platform dari
    konteks Hermes.
-   `message_to`: mengirim pesan kepada pengguna internal.
-   `get_messages`: mengambil inbox pengguna aktif, dengan opsi unread
    dan limit.
-   `mark_message_read`: menandai pesan sebagai sudah dibaca.

Pertimbangkan apakah resolusi identitas harus berjalan otomatis dalam
lifecycle atau hook, bukan sebagai tool yang dipanggil Agent. Jangan
membuka tool yang memberi Agent kendali atas external identity mentah.

Tools tulis seperti `message_to` harus memiliki deskripsi yang jelas,
validasi input, dan penanganan approval sesuai kebijakan Hermes.

## 11. Konfigurasi

Konfigurasi minimal:

-   Base URL LuwyHub Core.
-   Integration credential.
-   Timeout HTTP.
-   Batas jumlah pesan per request.
-   Pengaturan logging.

Gunakan settings dan secrets API resmi SDK jika tersedia pada versi
target. Sediakan contoh konfigurasi tanpa credential sungguhan.

## 12. Error handling

Tangani setidaknya:

-   Core tidak dapat dijangkau.
-   Timeout.
-   HTTP 4xx dan 5xx.
-   JSON response tidak valid.
-   Credential tidak valid.
-   Identity gagal di-resolve.
-   Penerima tidak ditemukan.
-   Pesan tidak ditemukan.
-   Pengguna tidak memiliki akses.
-   Konfigurasi tidak lengkap.

Jangan retry pengiriman pesan tanpa idempotency protection. Hindari
pesan ganda.

Log harus membantu diagnosis tanpa membocorkan credential, isi pesan,
atau identitas sensitif yang tidak diperlukan.

## 13. Skills untuk pengembangan

Cline harus memastikan Skills berikut tersedia dan membaca `SKILL.md`
sebelum mengerjakan bagian terkait.

Skills yang sudah ada di LuwyHub:

-   `tdd`
-   `code-review`
-   `diagnosing-bugs`
-   `domain-modeling`

Pertahankan Skills tersebut. Jangan memasang duplikat.

Cline harus mencari Skills tambahan yang relevan untuk pekerjaan plugin
Hermes dan Python, misalnya:

-   Python development dan Python testing.
-   MCP development atau MCP integration, untuk memahami kontrak
    integrasi yang relevan.
-   Hermes plugin development, jika tersedia.
-   API integration dan secure credential handling.

Jangan mengarang nama Skill atau menganggap Skill tersedia. Cari sumber
Skill yang valid, periksa isi dan lisensinya, lalu pilih yang
benar-benar relevan.

### 13.1 Instalasi ke LuwyHub Skills Registry

Tujuan pengguna adalah menyimpan Skills terpilih di Skills Registry
LuwyHub agar dapat diakses melalui MCP LuwyHub.

Alur yang harus dilakukan Cline:

1.  Periksa koneksi MCP LuwyHub.
2.  Panggil `list_skills` untuk memeriksa Skills yang sudah terpasang.
3.  Cari Skills tambahan dari sumber yang relevan.
4.  Tinjau `SKILL.md`, sumber, dan kebutuhan dependency.
5.  Hindari memasang Skill duplikat atau Skill yang tidak relevan.
6.  Gunakan tool MCP `add_skill` milik LuwyHub untuk memasang Skill yang
    dipilih.
7.  Verifikasi hasil dengan `list_skills`.
8.  Panggil `get_skill` untuk memastikan isi Skill dapat dibaca.
9.  Laporkan nama, sumber, dan hasil verifikasi setiap Skill.

Jangan menganggap memasang Skill ke workspace Cline sama dengan
memasangnya ke LuwyHub Registry. Target instalasi adalah LuwyHub
Registry melalui MCP LuwyHub.

Jika MCP LuwyHub belum terhubung atau tool yang diperlukan tidak
tersedia, berhenti dan berikan instruksi kepada pengguna. Jangan
mengklaim instalasi berhasil.

## 14. MCP Context7

Context7 wajib tersedia di Cline selama pengembangan plugin.

Tujuan Context7:

-   Mengambil dokumentasi library sesuai versi.
-   Memeriksa API Python dan Pydantic.
-   Memeriksa dokumentasi Hermes SDK bila tersedia di Context7.
-   Mengurangi penggunaan API usang atau contoh yang tidak cocok dengan
    versi terpasang.

Dokumentasi Context7: https://context7.com/docs/resources/all-clients

Pengguna memasang dan menghubungkan MCP Context7 di Cline. Cline harus
memeriksa ketersediaannya sebelum implementasi.

Setelah terhubung:

-   Gunakan Context7 untuk dokumentasi library dan API yang relevan.
-   Cari dokumentasi Hermes SDK resmi secara langsung jika Hermes SDK
    belum tersedia di Context7.
-   Utamakan dokumentasi yang sesuai dengan versi dependency dan Hermes
    yang terpasang.
-   Jangan menyatakan Context7 aktif sebelum tool-nya terlihat dan
    berhasil dipanggil.

Cline tidak boleh mengubah konfigurasi MCP pengguna tanpa persetujuan.

## 15. Testing

Gunakan testing resmi Hermes SDK, termasuk `TestHost` dan `FakeServices`
jika tersedia di versi target.

Cakupan minimal:

-   Plugin berhasil dimuat.
-   Tool terdaftar dengan schema yang benar.
-   Parsing dan validasi konfigurasi.
-   HTTP success dan error.
-   Timeout dan koneksi gagal.
-   Resolusi identity baru dan lama.
-   Pengiriman pesan.
-   Inbox dan filter unread.
-   Mark as read.
-   Penolakan akses lintas pengguna.
-   Credential tidak muncul dalam log.
-   Cleanup resource saat plugin dinonaktifkan.

Tambahkan integration test terhadap Core yang berjalan. Unit test tidak
boleh memerlukan koneksi WhatsApp atau Telegram sungguhan.

## 16. Validasi dan instalasi plugin

Gunakan perintah resmi yang tersedia di Hermes target.

Dokumentasi SDK menyebut alur validasi seperti:

``` bash
hermes plugins manifest ./luwyhub-hermes-plugin
hermes plugins manifest ./luwyhub-hermes-plugin --check
hermes plugins validate ./luwyhub-hermes-plugin --require-sdk
```

Periksa `--help` terlebih dahulu. Jangan menjalankan perintah yang tidak
tersedia pada versi terpasang.

Setelah validasi:

-   Gunakan `hermes plugins doctor` bila tersedia.
-   Uji plugin di profile sementara.
-   Periksa `hermes plugins list` dan log pemuatan.
-   Instal atau aktifkan pada profile pengguna hanya setelah mendapat
    persetujuan.
-   Jangan mengubah plugin lain atau konfigurasi Hermes yang tidak
    terkait.

## 17. Struktur repository kandidat

``` text
luwyhub-hermes-plugin/
├── plugin.yaml
├── pyproject.toml
├── README.md
├── PRD.md
├── .gitignore
├── luwyhub_hermes/
│   ├── __init__.py
│   ├── config.py
│   ├── client.py
│   ├── identity.py
│   ├── message.py
│   └── errors.py
└── tests/
    ├── test_config.py
    ├── test_client.py
    ├── test_identity.py
    └── test_message.py
```

Struktur ini hanya usulan awal. Sesuaikan dengan format package native
Hermes SDK. Jangan membuat file kosong atau lapisan abstraksi tanpa
kebutuhan.

## 18. Tahapan pengerjaan

### Tahap 1: Audit tanpa mengubah file

-   Audit versi Hermes dan `hermes_sdk`.
-   Periksa dokumentasi SDK yang sesuai.
-   Periksa format plugin native dan manifest.
-   Periksa cara mendapatkan channel dan sender metadata.
-   Periksa konfigurasi secret, settings, setup, dan cleanup.
-   Audit repository LuwyHub Core dan status Identity serta Message API.
-   Periksa MCP Context7 dan MCP LuwyHub.
-   Periksa Skills yang tersedia di LuwyHub Registry.
-   Laporkan temuan dan gap. Jangan mulai implementasi.

### Tahap 2: Persiapan dokumentasi dan Skills

-   Pastikan Context7 tersedia di Cline.
-   Pastikan Skills pengembangan yang relevan telah ditinjau.
-   Instal Skills terpilih ke LuwyHub Registry melalui MCP `add_skill`.
-   Verifikasi dengan `list_skills` dan `get_skill`.
-   Buat daftar kontrak HTTP yang diperlukan.

### Tahap 3: Selesaikan LuwyHub Core

Sebelum plugin diimplementasikan, pastikan Core:

-   Berjalan dengan `uv run senzju`.
-   Memiliki Identity API.
-   Memiliki Message API.
-   Memvalidasi otorisasi pengguna.
-   Memiliki response envelope yang konsisten.
-   Lulus test untuk operasi Identity dan Message.

Jangan mengubah perintah startup yang sudah digunakan tanpa alasan dan
persetujuan.

### Tahap 4: Desain plugin

-   Tentukan tool dan schema.
-   Tentukan sumber identitas dari Hermes context.
-   Tentukan autentikasi plugin ke Core.
-   Tentukan error mapping.
-   Tentukan konfigurasi dan secret handling.
-   Minta persetujuan sebelum implementasi.

### Tahap 5: Implementasi plugin

-   Bootstrap package Python native Hermes.
-   Gunakan `hermes_sdk`.
-   Implementasikan HTTP client.
-   Implementasikan Identity integration.
-   Implementasikan Message tools.
-   Tambahkan logging dan error handling.
-   Tambahkan test.

### Tahap 6: Validasi dan integrasi

-   Jalankan validator Hermes.
-   Jalankan plugin doctor bila tersedia.
-   Uji pada profile sementara.
-   Uji koneksi ke Core.
-   Uji seluruh skenario Identity dan Message.
-   Uji batas otorisasi dan error.

### Tahap 7: Instalasi pengguna

-   Tampilkan ringkasan perubahan.
-   Minta persetujuan.
-   Instal dan aktifkan plugin pada Hermes pengguna.
-   Verifikasi tools muncul dan berfungsi.
-   Dokumentasikan cara update dan uninstall.

## 19. Kriteria penerimaan

Prototype diterima jika:

1.  Plugin menggunakan Python SDK resmi Hermes.
2.  Plugin dimuat melalui mekanisme native Hermes.
3.  Tidak ada penggunaan Rust atau executable MCP eksternal.
4.  Plugin mengambil identitas dari konteks Hermes yang tepercaya.
5.  Identity API menghasilkan `user_id` internal yang benar.
6.  Agent dapat mengirim pesan internal.
7.  Agent dapat membaca inbox pengguna aktif.
8.  Agent dapat menandai pesan milik pengguna aktif sebagai sudah
    dibaca.
9.  Core menolak akses lintas pengguna.
10. Credential tidak bocor.
11. Test dan validasi Hermes lulus.
12. Skills relevan terpasang dan terverifikasi di LuwyHub Registry.
13. Context7 terhubung dan digunakan untuk dokumentasi.
14. Memory tidak diimplementasikan.

## 20. Instruksi kerja untuk Cline

Cline bertanggung jawab atas audit, desain, implementasi, testing,
dokumentasi, dan integrasi plugin.

Aturan kerja:

-   Mulai dari Tahap 1. Audit dahulu dan jangan mengubah file.
-   Baca PRD ini sampai selesai.
-   Gunakan Context7 untuk dokumentasi library dan API.
-   Gunakan dokumentasi Hermes resmi untuk API `hermes_sdk`.
-   Baca Skills relevan sebelum mengerjakan tugas.
-   Instal Skills terpilih ke LuwyHub Registry melalui MCP LuwyHub,
    bukan hanya ke workspace Cline.
-   Pengguna memasang dan menghubungkan MCP Context7 atau MCP tambahan
    yang dibutuhkan.
-   Jangan mengklaim MCP atau Skill tersedia sebelum memverifikasi.
-   Jangan mengimpor modul internal Hermes.
-   Jangan menggunakan API legacy `register(ctx)` untuk plugin baru.
-   Jangan mengasumsikan field event Hermes. Verifikasi dari SDK dan
    versi terpasang.
-   Jangan mengimplementasikan Memory.
-   Jangan mengubah Core atau instalasi Hermes tanpa persetujuan.
-   Setelah setiap tahap, laporkan perubahan, keputusan, hasil test, dan
    pekerjaan tersisa.
-   Minta persetujuan sebelum berpindah ke tahap implementasi yang
    mengubah file atau instalasi pengguna.

## 21 Lokasi proyek:

LuwyHub Adapter:
/home/lnxx/projects/luwyhub-adaptor

LuwyHub Core:
/home/lnxx/projects/luwyhub

Kedua proyek merupakan repository terpisah.

Aturan:
- Kerjakan plugin hanya di repository LuwyHub Adapter.
- LuwyHub Core hanya boleh dibaca dan diaudit.
- Jangan mengubah file, konfigurasi, database, atau service Core.
- Jangan mencampurkan dependency dan source code kedua proyek.
- Komunikasi keduanya menggunakan HTTP API.