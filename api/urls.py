from django.urls import path
from . import views

urlpatterns = [
    path('', views.health_check, name='health_check'),
    path('encrypt/', views.encrypt_pdf, name='encrypt_pdf'),
    path('unlock/<str:file_id>/', views.unlock_pdf, name='unlock_pdf'),
    path('pdf/merge/', views.merge_pdfs, name='merge_pdfs'),
    path('images-to-pdf/', views.images_to_pdf, name='images_to_pdf'),
    path('pdf-to-images/', views.pdf_to_images, name='pdf_to_images'),
    path('doc-to-pdf/', views.doc_to_pdf, name='doc_to_pdf'),
    path('pdf-to-doc/', views.pdf_to_doc, name='pdf_to_doc'),
    path('ppt-to-pdf/', views.ppt_to_pdf, name='ppt_to_pdf'),
    path('pdf-to-ppt/', views.pdf_to_ppt, name='pdf_to_ppt'),
    path('ocr/', views.ocr_extract, name='ocr_extract'),
    path('password-protect/', views.password_protect, name='password_protect'),
]
