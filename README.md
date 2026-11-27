<div align="center">

# 🚀 FaceAttend — Smart Biometric Attendance System
### *Inovasi Presensi Wajah Cerdas dengan Liveness Detection Real-Time Anti-Spoofing*

[![TRASPAC Competition 2027](https://img.shields.io/badge/TRASPAC%20Competition-2027-blue?style=for-the-badge&logo=target)](https://trascom.traspac.id/)
[![Category](https://img.shields.io/badge/Category-Web%2FMobile%20Apps-brightgreen?style=for-the-badge)](https://trascom.traspac.id/)
[![Theme](https://img.shields.io/badge/Theme-Innovate%20to%20Elevate%20the%20Future%20with%20Tech-orange?style=for-the-badge)](https://trascom.traspac.id/)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI%20%7C%20Python%203.12-009688?style=for-the-badge&logo=fastapi)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/Frontend-React%2018%20%7C%20TailwindCSS-61DAFB?style=for-the-badge&logo=react)](https://react.dev/)
[![Database](https://img.shields.io/badge/Database-MariaDB%20%2F%20MySQL-003545?style=for-the-badge&logo=mariadb)](https://mariadb.org/)
[![Tests](https://img.shields.io/badge/Tests-21%20Passed%20100%25-success?style=for-the-badge&logo=pytest)](https://docs.pytest.org/)

</div>

---

## 📌 Ringkasan Proyek (Executive Summary)

**FaceAttend** adalah sistem manajemen presensi biometrik modern berbasis web (*end-to-end full-stack*) yang dirancang untuk mengatasi kelemahan mendasar sistem absensi konvensional: **kecurangan titip absen (*buddy punching*)** dan **pemalsuan identitas (*photo spoofing*)**.

Dikembangkan secara khusus untuk ajang **TRASPAC COMPETITION 2027** dalam kategori **Web/Mobile Apps**, FaceAttend memadukan teknologi **Computer Vision (MediaPipe FaceMesh & DeepFace / Facenet512)** dengan arsitektur web modern yang aman, cepat, dan mudah di-deploy.

### 🎯 Kesesuaian Tema TRASPAC Competition 2027
- **Tema Utama**: *"Innovate to Elevate the Future with Tech"*
- **Sub-Tema**: **Kehidupan Sehari-hari (Daily Life)** & **Pendidikan**
- **Solusi Nyata**:
  - Di lingkungan **Pendidikan (SMK/SMA/MA/Kampus)**: Mengotomatisasi absensi siswa/guru tanpa kontak fisik, mencegah kecurangan, dan mencatat keterlambatan secara otomatis.
  - Di lingkungan **Perusahaan/Instansi**: Memberikan audit log jam masuk (*Check-In*) dan jam pulang (*Check-Out*) yang transparan dan akurat.

---

## ✨ Fitur Unggulan Sistem

### 1. 🛡️ Anti-Spoofing Liveness Detection (Wajib Kedip 2x)
- **100% Client-Side di Browser**: Menggunakan **MediaPipe FaceMesh** (468 landmark wajah) yang dieksekusi secara lokal via WebAssembly tanpa membebani GPU/server.
- **Eye Aspect Ratio (EAR) State Machine**: Sistem mendeteksi kedipan mata alami pengguna secara real-time.
- **Proteksi Keamanan Reset Otomatis**:
  - **Wajah Sempat Hilang**: Jika wajah keluar dari frame kamera (meskipun sesaat), counter kedipan langsung di-reset ke `0 / 2`.
  - **Pergantian Wajah (*Face Swap*)**: Sistem melacak pergeseran posisi hidung dan proporsi wajah. Jika orang berganti tiba-tiba, verifikasi langsung dibatalkan.
  - **Multi-Face Protection**: Jika terdeteksi lebih dari 1 orang di depan kamera, pemindaian diblokir otomatis.
- **Laplacian Blur Filter**: Mencegah pemindaian foto cetak buram atau layar HP (*re-screen attack*).

### 2. ⚡ Dual Mode Attendance: Absen Masuk & Absen Keluar
- Tombol mode interaktif untuk memilih **Absen Masuk (`CHECK_IN`)** atau **Absen Keluar (`CHECK_OUT`)**.
- Pergantian mode secara otomatis me-reset kedipan untuk memastikan keaslian pengguna.
- Database mengunci presensi ganda melalui *Composite Unique Constraint* `(user_id, attendance_date, session_code, attendance_type)`.

### 3. ⏱️ Kebijakan Jadwal Masuk & Pulang Otomatis
- **Absen Masuk (Check-In)**:
  - 🟢 **Tepat Waktu (`ON_TIME`)**: Datang pada atau sebelum jam masuk resmi (misal $\le$ 08:00).
  - 🟡 **Dispensasi (`TOLERATED`)**: Datang dalam rentang masa tenggang (misal 08:01 – 08:15).
  - 🔴 **Terlambat (`LATE`)**: Datang setelah batas dispensasi terlewati (dilengkapi kalkulasi menit keterlambatan).
- **Absen Keluar (Check-Out)**:
  - 🟣 **Sesuai Jadwal (`PRESENT`)**: Pulang pada atau setelah jam kerja selesai (misal $\ge$ 17:00).
  - 🟠 **Pulang Awal (`EARLY_LEAVE`)**: Pulang sebelum jam kerja selesai (dilengkapi catatan menit selisih waktu).

### 4. 📷 Multi-Webcam Selector (Support USB Plug-in External Cam)
- Mendukung kamera laptop internal maupun **Webcam Eksternal USB** colokan.
- Dropdown pemilih kamera langsung pada antarmuka Kiosk Scanner dan Registrasi Wajah.

### 5. 🚫 100% Kamera Langsung (Zero Photo Upload Bypass)
- Seluruh celah bypass upload foto lokal telah dihapus total. Pendaftaran maupun presensi wajib menggunakan kamera langsung secara real-time.

### 6. 📊 Dashboard Analytics, Audit Log & Ekspor CSV
- Ringkasan KPI kehadiran harian, grafik tren 7 hari, persentase kedisiplinan, riwayat kehadiran dengan filter tanggal/status, serta ekspor file spreadsheet CSV.

### 7. 🔐 Keamanan & Privasi Data Biometrik
- Password dienkripsi menggunakan algoritma `bcrypt`.
- Endpoint admin diamankan menggunakan **JWT Bearer Token** (HMAC-SHA256).
- **Prinsip Privasi**: Foto mentah **tidak pernah disimpan ke disk atau database**. Sistem hanya menyimpan vektor representasi matematika (*512-dimensional embedding*) yang tidak dapat direkonstruksi kembali menjadi foto wajah asli.

---

## 🏗️ Arsitektur & Tech Stack

```text
                                  ┌────────────────────────────────────────┐
                                  │      React 18 + Vite + TailwindCSS     │
                                  │  - MediaPipe FaceMesh (EAR Liveness)   │
                                  │  - USB Webcam Selector                 │
                                  │  - Kiosk Scanner & Admin Dashboard     │
                                  └───────────────────┬────────────────────┘
                                                      │ HTTP / REST (Axios)
                                                      ▼
                                  ┌────────────────────────────────────────┐
                                  │          FastAPI (Python 3.12)         │
                                  │  - JWT Bearer Authentication           │
                                  │  - Pydantic v2 Request Validation      │
                                  │  - OpenCV + SFace/Facenet512 Vector    │
                                  │  - Attendance Policy Engine            │
                                  └───────────────────┬────────────────────┘
                                                      │ SQLAlchemy ORM
                                                      ▼
                                  ┌────────────────────────────────────────┐
                                  │     MariaDB 10.11 / MySQL (Port 3307)  │
                                  │  - Foreign Key Cascade                 │
                                  │  - Unique Composite Constraints        │
                                  │  - Alembic Versioned Migrations        │
                                  └────────────────────────────────────────┘
```

| Layer | Komponen / Teknologi | Keterangan |
| :--- | :--- | :--- |
| **Frontend** | React 18, Vite 6, Tailwind CSS, Lucide Icons | Antarmuka responsif, modern, dan cepat |
| **Client Vision** | MediaPipe FaceMesh (WASM) | Deteksi 468 titik wajah & kalkulasi EAR kedipan mata |
| **Backend** | Python 3.12, FastAPI, Uvicorn | REST API asinkron dengan performa tinggi |
| **Biometrics** | OpenCV, DeepFace (Facenet512 / SFace) | Ekstraksi 512-dim embedding & Cosine Distance Matching |
| **Database** | MariaDB 10.11 / MySQL 8.0 | Docker container dengan indexing & constraint kuat |
| **Security** | Passlib (Bcrypt), PyJWT | Hashing password dan manajemen session token JWT |
| **Testing** | Pytest (Backend) & Vitest (Frontend) | 21 backend unit & integration tests lulus 100% |

---

## 📁 Struktur Direktori Proyek

```text
AbsentFR/
├── start.sh                      # Script otomatis 1-klik untuk menjalankan seluruh sistem
├── docker-compose.yml            # Konfigurasi container database MariaDB (Port 3307)
├── README.md                     # Dokumentasi resmi proyek
├── .gitignore                    # Konfigurasi pengecualian file git
│
├── backend/                      # Backend FastAPI Python
│   ├── app/
│   │   ├── api/v1/               # Router endpoints (auth, users, attendance, settings, etc.)
│   │   ├── core/                 # Konfigurasi sistem (config.py) & security (security.py)
│   │   ├── db/                   # Koneksi SQLAlchemy session & base declarative
│   │   ├── models/               # ORM Database Models (Admin, User, FaceProfile, Attendance)
│   │   ├── schemas/              # Pydantic Schemas untuk validasi input/output API
│   │   ├── services/             # Logika biometrik, liveness check, dan aturan jadwal absensi
│   │   └── main.py               # Entrypoint FastAPI & database seeder otomatis
│   ├── alembic/                  # Database migration scripts
│   ├── tests/                    # 21 unit & integration test suites
│   ├── requirements.txt          # Dependensi Python
│   ├── .env.example              # Template variabel lingkungan backend
│   └── .env                      # Variabel lingkungan backend aktif
│
└── frontend/                     # Frontend React + Vite
    ├── src/
    │   ├── components/           # Komponen UI modular (cards, badges, modals)
    │   ├── context/              # AuthContext untuk session JWT login
    │   ├── layouts/              # DashboardLayout & Sidebar navigasi
    │   ├── pages/                # Halaman Scanner, Dashboard, Users, Registrasi, History, Settings
    │   ├── services/             # Axios API client dengan error handling
    │   ├── App.jsx               # Konfigurasi rute React Router DOM
    │   └── main.jsx              # Entrypoint aplikasi React
    ├── public/
    │   └── mediapipe/            # Model aset lokal MediaPipe FaceMesh (WASM & binary)
    └── package.json              # Dependensi Frontend (npm/bun)
```

---

## 🚀 Panduan Instalasi & Cara Menjalankan

### Syarat Perangkat (Prerequisites)
Pastikan komputer Anda telah terinstal:
- **Docker & Docker Compose** (untuk database)
- **Python 3.12**
- **Node.js (v18+)** atau **Bun**
- Kamera webcam internal atau webcam USB eksternal

---

### CARA 1: Menjalankan Otomatis (Sangat Direkomendasikan ⭐)
Cukup jalankan script otomasi yang telah kami sediakan di root folder:

```bash
chmod +x start.sh
./start.sh
```

**Apa yang dilakukan script ini secara otomatis?**
1. Memvalidasi file `.env`.
2. Menyalakan container database MariaDB di port `3307`.
3. Menyiapkan Python virtual environment (`backend/.venv`) dan menginstal seluruh package `requirements.txt`.
4. Menjalankan migrasi database via Alembic.
5. Menginstal package frontend (`node_modules`) bila belum ada.
6. Men-seed akun admin otomatis (`admin` / `admin123`).
7. Menyalakan Backend API (`http://localhost:8001`) dan Frontend Web (`http://localhost:5173`).

---

### CARA 2: Menjalankan Manual Langkah Demi Langkah (Step-by-Step)

Bila Anda ingin menjalankan setiap service secara manual di terminal terpisah:

#### Langkah 1: Jalankan Database MariaDB
```bash
docker compose up -d
```
*Database akan aktif pada port `3307` dengan nama database `faceattend`.*

#### Langkah 2: Setup & Jalankan Backend
1. Masuk ke direktori backend:
   ```bash
   cd backend
   ```
2. Buat dan aktifkan Python virtual environment:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```
   *(Bagi pengguna Windows PowerShell: `.venv\Scripts\Activate.ps1`)*
3. Install dependensi Python:
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```
4. Pastikan file `.env` sudah ada:
   ```bash
   cp .env.example .env
   ```
5. Jalankan migrasi database:
   ```bash
   alembic upgrade head
   ```
6. Jalankan server FastAPI:
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
   ```
*Backend aktif di `http://localhost:8001`.*

#### Langkah 3: Setup & Jalankan Frontend
1. Buka terminal baru dan masuk ke direktori frontend:
   ```bash
   cd frontend
   ```
2. Install dependensi JavaScript:
   ```bash
   npm install
   ```
3. Jalankan server development Vite:
   ```bash
   npm run dev
   ```
*Frontend aktif di `http://localhost:5173`.*

---

## 🔑 Kredensial Login Bawaan

| Role | Username | Password | Akses URL |
| :--- | :--- | :--- | :--- |
| **Administrator** | `admin` | `admin123` | `http://localhost:5173/login` |
| **Kiosk Scanner (Publik)** | *(Tanpa Login)* | *(Tanpa Login)* | `http://localhost:5173/scanner` |

---

## 🧪 Pengujian Otomatis (Testing)

### Menjalankan Pytest Backend (21 Test Cases)
```bash
cd backend
.venv/bin/pytest -v
```
**Hasil Pengujian:**
- Autentikasi JWT & proteksi endpoint: **Passed**
- CRUD Pegawai/Siswa & validasi Pydantic: **Passed**
- Matematika Vektor (Cosine Distance & Centroid Aggregation): **Passed**
- Pencocokan wajah & penolakan wajah asing: **Passed**
- Deteksi presensi masuk, toleransi dispensasi, keterlambatan, dan pulang awal: **Passed**
- Pencegahan presensi ganda di hari yang sama: **Passed**
- Format ekspor laporan CSV: **Passed**
- **Ringkasan**: `21 passed in 22.92s (100% SUCCESS)`

### Menjalankan Build Frontend
```bash
cd frontend
npm run build
```
**Hasil Build:** `1660 modules transformed, dist built with 0 errors`.

---

## 🌐 Dokumentasi API (Interactive Swagger)

FastAPI secara otomatis menyediakan dokumentasi interaktif yang dapat diakses langsung melalui browser saat backend berjalan:
- **Swagger UI**: [http://localhost:8001/docs](http://localhost:8001/docs)
- **ReDoc**: [http://localhost:8001/redoc](http://localhost:8001/redoc)

---

## 📤 Panduan Upload ke GitHub (Untuk Peserta Lomba)

Sesuai ketentuan **Guide Book TRASPAC Competition 2027 (Halaman 10)**, link repository GitHub wajib disertakan pada dokumen **Pitch Deck**. Berikut langkah mudah untuk mem-push source code ini ke akun GitHub Anda:

1. **Buat Repository Baru di GitHub**:
   - Buka [github.com/new](https://github.com/new).
   - Beri nama repository, misalnya: `FaceAttend-Traspac2027`.
   - Pilih visibilitas **Public**.
   - **Jangan** centang *"Add a README file"* (karena kita sudah punya README lengkap ini).
   - Klik **Create repository**.

2. **Jalankan Perintah Git di Terminal Proyek Ini**:
   ```bash
   # 1. Pastikan berada di root direktori project
   cd /home/karllo/Projects/AbsentFR

   # 2. Tambahkan seluruh file proyek ke git tracking
   git add .

   # 3. Lakukan commit pertama
   git commit -m "feat: initial commit FaceAttend for TRASPAC Competition 2027"

   # 4. Hubungkan ke repository GitHub Anda (ganti URL dengan link repo GitHub Anda)
   git remote add origin https://github.com/USERNAME_ANDA/FaceAttend-Traspac2027.git

   # 5. Push ke branch main di GitHub
   git push -u origin main
   ```

3. **Salin Link Repository**:
   - Salin URL GitHub Anda (contoh: `https://github.com/USERNAME_ANDA/FaceAttend-Traspac2027`) dan tempelkan ke slide **Pitch Deck** serta formulir pendaftaran TRASPAC Competition.

---

## 🏆 Kepatuhan Terhadap Aspek Penilaian TRASPAC 2027

| Aspek Penilaian | Bobot | Implementasi FaceAttend |
| :--- | :---: | :--- |
| **Logika Code** | **15%** | Algoritma EAR MediaPipe liveness detection, Cosine distance matching, Three-Tier schedule policy engine. |
| **User Interface** | **15%** | Desain modern, clean, responsif, Tailwind CSS, animasi radar scan, feedback warna dinamis. |
| **Keamanan Aplikasi** | **10%** | Password bcrypt, JWT Bearer Token, Database Unique Constraint, privasi biometrik murni vektor. |
| **Easy Development** | **10%** | Script otomatis 1-klik `./start.sh` dan Docker Compose MariaDB tanpa instalasi manual yang rumit. |
| **Kreativitas Ide** | **10%** | Anti-spoofing interaktif 2x kedipan client-side di browser tanpa server GPU mahal, multi-camera USB selector. |
| **Performa Sistem** | **10%** | Client-side tracking di-throttle 15 FPS (hemat CPU), pencocokan wajah backend < 200ms. |
| **Pengetahuan Dasar Code** | **10%** | Arsitektur modular dan rapi (Service Pattern, Schemas, Routers, Models). |
| **Penggunaan Database** | **10%** | Relasional MariaDB/MySQL dengan ORM SQLAlchemy, foreign key cascade, dan migrasi Alembic. |
| **Kerapihan Code** | **10%** | Indentasi konsisten, dokumentasi komentar lengkap, test suite pytest 21 passed. |
| **TOTAL** | **100%** | **Potensi Nilai Maksimal untuk Menjadi Juara TRASPAC Competition 2027** |

---

<div align="center">
  <b>Dibuat untuk TRASPAC Competition 2027</b><br>
  <i>"Innovate to Elevate the Future with Tech" — PT TRASPAC Makmur Sejahtera</i>
</div>
