import hashlib
import uuid
from django.db import models


class EncryptedFile(models.Model):
    file_id = models.CharField(max_length=64, unique=True, db_index=True)
    original_filename = models.CharField(max_length=255)
    encrypted_path = models.CharField(max_length=512)
    password_hash = models.CharField(max_length=128)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'encrypted_files'

    @staticmethod
    def hash_password(password: str) -> str:
        return hashlib.sha256(password.encode()).hexdigest()

    def check_password(self, password: str) -> bool:
        return self.password_hash == self.hash_password(password)

    def __str__(self):
        return f"{self.original_filename} ({self.file_id})"
