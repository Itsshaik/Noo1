import os
import uuid
import io
import tempfile
import zipfile
from pathlib import Path
from django.conf import settings


def generate_file_id():
    return str(uuid.uuid4())


def get_temp_file_path(filename):
    return settings.TEMP_FILES_DIR / filename


def get_encrypted_file_path(file_id, filename):
    file_dir = settings.ENCRYPTED_FILES_DIR / file_id
    os.makedirs(file_dir, exist_ok=True)
    return file_dir / filename


def save_uploaded_file(uploaded_file, destination):
    with open(destination, 'wb') as f:
        for chunk in uploaded_file.chunks():
            f.write(chunk)
    return destination


def cleanup_temp_file(filepath):
    try:
        if os.path.exists(filepath):
            os.remove(filepath)
    except Exception:
        pass


def cleanup_directory(dirpath):
    try:
        import shutil
        if os.path.exists(dirpath):
            shutil.rmtree(dirpath)
    except Exception:
        pass


def create_zip_from_files(files, zip_filename):
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
        for filename, file_data in files:
            zip_file.writestr(filename, file_data)
    zip_buffer.seek(0)
    return zip_buffer


def get_file_extension(filename):
    return Path(filename).suffix.lower()


def sanitize_filename(filename):
    import re
    filename = os.path.basename(filename)
    filename = re.sub(r'[^\w\s\-\.]', '', filename)
    return filename[:255]


def get_mime_type(filename):
    extension = get_file_extension(filename)
    mime_types = {
        '.pdf': 'application/pdf',
        '.doc': 'application/msword',
        '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        '.ppt': 'application/vnd.ms-powerpoint',
        '.pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.png': 'image/png',
        '.gif': 'image/gif',
        '.zip': 'application/zip',
        '.txt': 'text/plain',
    }
    return mime_types.get(extension, 'application/octet-stream')
