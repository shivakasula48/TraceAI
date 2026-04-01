# TraceAI — Find Missing Persons Using AI

A Flask-based web application that uses deep-learning facial recognition to cross-reference uploaded photos against a local database of missing persons. Upload a photo, and the AI instantly compares every face in it against 500+ stored identities, returning match results with confidence scores.

---

## Table of Contents

- [About](#about)
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Installation & Setup](#installation--setup)
- [Usage](#usage)
- [How It Works](#how-it-works)
- [Admin Panel](#admin-panel)
- [API Routes](#api-routes)
- [Known Limitations](#known-limitations)
- [Future Improvements](#future-improvements)
- [License](#license)

---

## About

TraceAI was built to automate the facial identification process for search-and-rescue teams, investigators, and the general public assisting in locating missing persons. Instead of manually comparing a submitted photo against hundreds of records, the system uses 128-dimensional facial embeddings (powered by dlib's deep metric learning) to deliver instant, accurate matches.

The application runs entirely offline — no external API calls, no cloud dependencies. All face encodings are computed locally using dlib's pre-trained ResNet model, which achieves 99.38% accuracy on the LFW benchmark. Any confirmed match returns a human-readable confidence percentage and advises the user to alert local authorities.

---

## Features

- **Multi-Face Detection** — Detects and matches every face in an uploaded image (supports crowd photos)
- **Confidence Scoring** — Color-coded confidence badges (High ≥80%, Medium ≥60%, Low <60%)
- **Password-Protected Admin Panel** — Upload new persons, delete existing records, and manage the database through a secure UI
- **Pickle Caching** — Face encodings are serialized to `.pkl` for instant startup without reprocessing
- **Live Database Sync** — One-click rebuild of the face encoding cache from the `known_faces/` directory
- **Client-Side Validation** — File type and size checks before upload (JPG/PNG only, 16MB max)
- **Server-Side Validation** — Extension whitelist, empty file detection, and face-presence verification
- **Glassmorphic UI** — Modern dark-mode interface with Inter font, gradient animations, and responsive layout
- **Automatic Cleanup** — Uploaded files are deleted immediately after processing

---

## Tech Stack

| Technology        | Role                                        |
|-------------------|---------------------------------------------|
| Python 3          | Backend runtime                             |
| Flask             | Web framework and routing                   |
| face_recognition  | High-level facial encoding and comparison   |
| dlib              | C++ deep learning engine (ResNet embeddings)|
| NumPy             | Vector distance computation                 |
| Pickle            | Face encoding serialization/caching         |
| HTML/CSS/JS       | Frontend with glassmorphic design           |

---

## Project Structure

```
TraceAI/
├── app.py                    # Flask application — routes, ML logic, admin auth
├── requirements.txt          # Python dependencies
├── setup.sh                  # One-command install & run script
├── encodings.pkl             # Auto-generated face encoding cache
├── known_faces/              # Database of missing person photos (507 records)
├── uploads/                  # Temporary storage for uploaded files (auto-cleaned)
├── static/
│   └── style.css             # Glassmorphic dark-mode stylesheet (Inter font, responsive)
└── templates/
    ├── index.html            # Upload interface with drag-to-upload and live preview
    ├── result.html           # Match results page with confidence badges
    ├── admin_login.html      # Password authentication gate
    └── admin_panel.html      # Dashboard for adding/removing persons from the database
```

---

## Prerequisites

The `dlib` library must compile native C++ code on your system. You need **CMake** and a C++ compiler installed before running `pip install`.

```bash
# Ubuntu / Debian
sudo apt update && sudo apt install cmake build-essential -y

# macOS (via Homebrew)
brew install cmake

# Windows
# Install CMake from https://cmake.org/download/ and add to PATH
```

---

## Installation & Setup

### Option A: Automated (Linux/macOS)

```bash
git clone <repo-url> && cd TraceAI
chmod +x setup.sh
./setup.sh
```

This creates a virtual environment, installs all dependencies, and starts the server.

### Option B: Manual

```bash
# 1. Clone the repository
git clone <repo-url> && cd TraceAI

# 2. Create and activate a virtual environment
python3 -m venv venv
source venv/bin/activate        # Linux/macOS
# venv\Scripts\activate         # Windows

# 3. Install dependencies (dlib compilation may take several minutes)
pip install -r requirements.txt

# 4. Add missing person photos to the database
#    Place photos in known_faces/ with naming format: Firstname_Lastname.jpg

# 5. Start the server
python app.py
```

The application will be available at **http://127.0.0.1:5000**

---

## Usage

1. Open `http://127.0.0.1:5000` in your browser.
2. Click the upload area and select a `.jpg` or `.png` photo containing one or more faces.
3. A live preview appears — click **"Initiate Deep Search"** to submit.
4. The result page displays:
   - **Match Found** — Each matched identity with a color-coded confidence score
   - **No Match** — If no faces in the photo match any database record
   - **Error** — If no face is detected, file is invalid, or database is empty

---

## How It Works

```
User uploads photo
        │
        ▼
  Face Detection ──── Extract 128-dim encoding for each face found
        │
        ▼
  Database Comparison ──── Compare against all cached encodings (tolerance: 0.5)
        │
        ▼
  Confidence Calculation ──── confidence = (1 - face_distance) × 100
        │
        ▼
  Result Rendering ──── Color-coded match cards or "No Match" response
        │
        ▼
  Cleanup ──── Uploaded image is deleted from disk
```

1. **Face Isolation** — The `face_recognition` library scans the uploaded image and extracts 128-dimensional facial embeddings for every distinct face found.
2. **Database Comparison** — Each extracted encoding is compared against every cached encoding in memory using Euclidean distance.
3. **Confidence Scoring** — Distance values are inverted to a 0–100% confidence scale. Matches below the 0.5 distance threshold are returned.
4. **Cleanup** — The uploaded file is immediately purged from disk after processing.

---

## Admin Panel

The admin panel provides a UI for managing the missing persons database without manual file operations.

### Accessing the Admin Panel

1. Click **"⚙️ Admin Control"** in the header bar
2. Enter the admin password to authenticate
3. Your session persists until you click **"🔓 Revoke System Access"** (logout)

### Admin Capabilities

| Action            | Description                                                  |
|-------------------|--------------------------------------------------------------|
| **Add Person**    | Upload a photo with a name — face encoding is extracted and cached instantly |
| **Delete Person** | Remove a person from the database and encoding cache in one click |
| **View Records**  | See all registered identities with a live record count       |
| **Logout**        | Ends the admin session and redirects to the public interface |

### Input Validation

- Person names are sanitized (alphanumeric and underscores only)
- Duplicate names are rejected
- Photos without a detectable face are rejected and not saved
- Only `.jpg`, `.jpeg`, and `.png` files are accepted

---

## API Routes

| Method | Route                  | Auth     | Description                                |
|--------|------------------------|----------|--------------------------------------------|
| GET    | `/`                    | Public   | Upload interface                           |
| POST   | `/detect`              | Public   | Process uploaded photo and return matches   |
| GET    | `/refresh-database`    | Public   | Rebuild the `.pkl` cache from `known_faces/`|
| GET    | `/admin/login`         | Public   | Admin login page                           |
| POST   | `/admin/login`         | Public   | Authenticate admin session                 |
| GET    | `/admin/panel`         | Admin    | Database management dashboard              |
| POST   | `/admin/upload-person` | Admin    | Add a new person to the database           |
| POST   | `/admin/delete-person` | Admin    | Remove a person from the database          |
| GET    | `/admin/logout`        | Admin    | End admin session                          |

---

## Known Limitations

- **O(N) Scaling** — Face comparison is linear against the database size. The pickle cache eliminates re-encoding on startup, but very large databases (10,000+ records) will increase per-query latency.
- **Single Server** — The application runs as a single Flask process. It is not designed for concurrent high-traffic deployment without a production WSGI server (e.g., Gunicorn).
- **No Persistent Sessions** — Admin sessions are stored in Flask's default cookie-based session and will reset on server restart.

---

## Future Improvements

- **Vector Database Integration** — Replace the `.pkl` file with PostgreSQL (`pgvector`) or Pinecone for scalable similarity search across millions of records.
- **Production Deployment** — Add Gunicorn/Nginx configuration, environment variable management, and HTTPS support.
- **Audit Logging** — Track admin actions (uploads, deletions) with timestamps and IP addresses.
- **Role-Based Access** — Support multiple admin accounts with different permission levels.
- **Batch Upload** — Allow admins to upload multiple person photos at once via ZIP file or folder drag-and-drop.

---

## License & Legal Notice

> **⚠️ IMPORTANT — READ BEFORE PROCEEDING**
>
> This project is a **commissioned freelance work**. All intellectual property rights, including but not limited to source code, assets, design, and documentation, are exclusively owned by the client who paid for this project.
>
> **Unauthorized downloading, cloning, forking, redistribution, or any form of reproduction of this repository is strictly prohibited and illegal.** Any violation may result in legal action under applicable intellectual property and copyright laws.
>
> This repository is hosted on GitHub solely for the owner's access and deployment purposes. If you are not the authorized owner, you do not have permission to use any part of this codebase.
>
> Please ensure compliance with local privacy laws and regulations when deploying facial recognition systems.
