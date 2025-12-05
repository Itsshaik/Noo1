# PDF Utilities Django Backend

## Overview

This is a Django REST API backend for the PDF Utilities mobile app. It provides various PDF and document manipulation services including encryption/decryption, merging, format conversions, and OCR text extraction.

## Project Structure

```
/
├── pdf_backend/          # Django project settings
│   ├── settings.py       # Main configuration with CORS and database
│   ├── urls.py           # Root URL routing
│   └── wsgi.py           # WSGI application
├── api/                  # Main API application
│   ├── models.py         # Database models (EncryptedFile)
│   ├── views.py          # All API endpoint handlers
│   ├── urls.py           # API URL routing
│   └── utils.py          # File handling utilities
├── media/                # Uploaded media files (auto-created)
├── temp_files/           # Temporary processing files (auto-created)
├── encrypted_files/      # Encrypted PDF storage (auto-created)
└── manage.py             # Django management script
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/` | GET | Health check and API info |
| `/api/encrypt/` | POST | Encrypt PDF with password + QR code (returns encrypted PDF) |
| `/api/unlock/<file_id>/` | POST | Unlock encrypted PDF with password |
| `/api/pdf/merge/` | POST | Merge multiple PDFs into one |
| `/api/images-to-pdf/` | POST | Convert images to PDF |
| `/api/pdf-to-images/` | POST | Extract PDF pages as images (ZIP for multiple) |
| `/api/doc-to-pdf/` | POST | Convert DOCX document to PDF |
| `/api/pdf-to-doc/` | POST | Convert PDF to DOCX document |
| `/api/ppt-to-pdf/` | POST | Convert PPTX presentation to PDF |
| `/api/pdf-to-ppt/` | POST | Convert PDF to PPTX presentation |
| `/api/ocr/` | POST | Extract text from images/PDFs using Tesseract |
| `/api/password-protect/` | POST | Add password protection to PDF |

## Database

The application uses PostgreSQL for persistent storage of encrypted file metadata:
- File ID and original filename
- Hashed passwords (SHA256)
- File expiration (7 days by default)

## Running the Server

Development:
```bash
python manage.py runserver 0.0.0.0:5000
```

Production:
```bash
gunicorn --bind 0.0.0.0:5000 --reuse-port pdf_backend.wsgi:application
```

## Dependencies

- Django 5.x with Django REST Framework
- PyPDF2 for PDF manipulation
- Pillow for image processing
- pytesseract for OCR
- pdf2image for PDF to image conversion
- python-docx for DOCX documents
- python-pptx for PPTX files
- qrcode for QR code generation
- reportlab for PDF creation
- psycopg2-binary for PostgreSQL
- dj-database-url for database configuration

## System Requirements

- Python 3.11+
- PostgreSQL database
- Tesseract OCR engine
- Poppler utils (for pdf2image)

## Configuration

- CORS is configured to allow all origins for mobile app compatibility
- File uploads support up to 50MB per file
- Encrypted files expire after 7 days

## Security Features

- Passwords are hashed using SHA256 before database storage
- Encrypted files are stored on disk with unique IDs
- QR codes contain file_id and password for easy unlocking
- Files can be unlocked via mobile app QR scanner

## Supported File Formats

- PDF: Full support for all operations
- Images: JPEG, PNG, GIF, WebP for OCR and conversion
- Documents: DOCX only (legacy DOC not supported)
- Presentations: PPTX only (legacy PPT not supported)
