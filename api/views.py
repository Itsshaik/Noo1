import os
import io
import json
import base64
from pathlib import Path
from datetime import timedelta

from django.conf import settings
from django.http import HttpResponse, FileResponse, JsonResponse
from django.utils import timezone
from rest_framework.decorators import api_view, parser_classes
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.response import Response
from rest_framework import status

import PyPDF2
from PyPDF2 import PdfReader, PdfWriter
from PIL import Image
import qrcode
from pdf2image import convert_from_path, convert_from_bytes
import pytesseract
from reportlab.lib.pagesizes import letter, A4
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from docx import Document
from pptx import Presentation
from pptx.util import Inches

from .models import EncryptedFile
from .utils import (
    generate_file_id,
    get_temp_file_path,
    get_encrypted_file_path,
    save_uploaded_file,
    cleanup_temp_file,
    cleanup_directory,
    create_zip_from_files,
    sanitize_filename,
    get_mime_type,
)


@api_view(['GET'])
def health_check(request):
    return Response({
        'status': 'ok',
        'message': 'PDF Utilities API is running',
        'version': '1.0.0',
        'endpoints': [
            '/api/encrypt/',
            '/api/unlock/<file_id>/',
            '/api/pdf/merge/',
            '/api/images-to-pdf/',
            '/api/pdf-to-images/',
            '/api/doc-to-pdf/',
            '/api/pdf-to-doc/',
            '/api/ppt-to-pdf/',
            '/api/pdf-to-ppt/',
            '/api/ocr/',
            '/api/password-protect/',
        ]
    })


@api_view(['POST'])
@parser_classes([MultiPartParser, FormParser])
def encrypt_pdf(request):
    try:
        uploaded_file = request.FILES.get('file')
        password = request.data.get('password')

        if not uploaded_file:
            return Response({'error': 'No file provided'}, status=status.HTTP_400_BAD_REQUEST)
        
        if not password:
            return Response({'error': 'No password provided'}, status=status.HTTP_400_BAD_REQUEST)

        file_id = generate_file_id()
        original_filename = sanitize_filename(uploaded_file.name)
        
        pdf_reader = PdfReader(uploaded_file)
        pdf_writer = PdfWriter()

        for page in pdf_reader.pages:
            pdf_writer.add_page(page)

        pdf_writer.encrypt(password)

        output_buffer = io.BytesIO()
        pdf_writer.write(output_buffer)
        output_buffer.seek(0)
        encrypted_data = output_buffer.getvalue()

        encrypted_path = get_encrypted_file_path(file_id, f"encrypted_{original_filename}")
        with open(encrypted_path, 'wb') as f:
            f.write(encrypted_data)

        EncryptedFile.objects.create(
            file_id=file_id,
            original_filename=original_filename,
            encrypted_path=str(encrypted_path),
            password_hash=EncryptedFile.hash_password(password),
            expires_at=timezone.now() + timedelta(days=7)
        )

        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr_data = json.dumps({'file_id': file_id, 'password': password})
        qr.add_data(qr_data)
        qr.make(fit=True)
        
        qr_img = qr.make_image(fill_color="black", back_color="white")
        qr_buffer = io.BytesIO()
        qr_img.save(qr_buffer, format='PNG')
        qr_buffer.seek(0)
        qr_base64 = base64.b64encode(qr_buffer.getvalue()).decode('utf-8')

        response = HttpResponse(encrypted_data, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="encrypted_{original_filename}"'
        response['X-File-Id'] = file_id
        response['X-QR-Code'] = qr_base64
        response['Access-Control-Expose-Headers'] = 'X-File-Id, X-QR-Code, Content-Disposition'
        
        return response

    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@parser_classes([MultiPartParser, FormParser])
def unlock_pdf(request, file_id):
    try:
        password = request.data.get('password')
        
        if not password:
            return Response({'error': 'No password provided'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            file_record = EncryptedFile.objects.get(file_id=file_id)
        except EncryptedFile.DoesNotExist:
            return Response({'error': 'File not found or expired'}, status=status.HTTP_404_NOT_FOUND)

        if file_record.expires_at and file_record.expires_at < timezone.now():
            return Response({'error': 'File has expired'}, status=status.HTTP_410_GONE)

        if not file_record.check_password(password):
            return Response({'error': 'Incorrect password'}, status=status.HTTP_403_FORBIDDEN)

        encrypted_path = file_record.encrypted_path
        
        if not os.path.exists(encrypted_path):
            return Response({'error': 'Encrypted file not found'}, status=status.HTTP_404_NOT_FOUND)

        pdf_reader = PdfReader(encrypted_path)
        
        if pdf_reader.is_encrypted:
            pdf_reader.decrypt(password)

        pdf_writer = PdfWriter()
        for page in pdf_reader.pages:
            pdf_writer.add_page(page)

        output_buffer = io.BytesIO()
        pdf_writer.write(output_buffer)
        output_buffer.seek(0)

        original_filename = file_record.original_filename
        response = HttpResponse(output_buffer.getvalue(), content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="unlocked_{original_filename}"'
        
        return response

    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@parser_classes([MultiPartParser, FormParser])
def merge_pdfs(request):
    try:
        files = request.FILES.getlist('files')
        
        if not files or len(files) < 2:
            return Response({'error': 'At least 2 PDF files are required'}, status=status.HTTP_400_BAD_REQUEST)

        pdf_writer = PdfWriter()

        for uploaded_file in files:
            try:
                pdf_reader = PdfReader(uploaded_file)
                for page in pdf_reader.pages:
                    pdf_writer.add_page(page)
            except Exception as e:
                return Response({'error': f'Error reading file {uploaded_file.name}: {str(e)}'}, 
                              status=status.HTTP_400_BAD_REQUEST)

        output_buffer = io.BytesIO()
        pdf_writer.write(output_buffer)
        output_buffer.seek(0)

        response = HttpResponse(output_buffer.getvalue(), content_type='application/pdf')
        response['Content-Disposition'] = 'attachment; filename="merged.pdf"'
        
        return response

    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@parser_classes([MultiPartParser, FormParser])
def images_to_pdf(request):
    try:
        files = request.FILES.getlist('files')
        if not files:
            files = request.FILES.getlist('file')
        
        if not files:
            return Response({'error': 'No images provided'}, status=status.HTTP_400_BAD_REQUEST)

        images = []
        for uploaded_file in files:
            try:
                img = Image.open(uploaded_file)
                if img.mode == 'RGBA':
                    img = img.convert('RGB')
                elif img.mode != 'RGB':
                    img = img.convert('RGB')
                images.append(img)
            except Exception as e:
                return Response({'error': f'Error reading image {uploaded_file.name}: {str(e)}'}, 
                              status=status.HTTP_400_BAD_REQUEST)

        if not images:
            return Response({'error': 'No valid images found'}, status=status.HTTP_400_BAD_REQUEST)

        output_buffer = io.BytesIO()
        
        if len(images) == 1:
            images[0].save(output_buffer, format='PDF')
        else:
            images[0].save(output_buffer, format='PDF', save_all=True, append_images=images[1:])
        
        output_buffer.seek(0)

        response = HttpResponse(output_buffer.getvalue(), content_type='application/pdf')
        response['Content-Disposition'] = 'attachment; filename="images_combined.pdf"'
        
        return response

    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@parser_classes([MultiPartParser, FormParser])
def pdf_to_images(request):
    try:
        uploaded_file = request.FILES.get('file')
        
        if not uploaded_file:
            return Response({'error': 'No PDF file provided'}, status=status.HTTP_400_BAD_REQUEST)

        pdf_bytes = uploaded_file.read()
        
        try:
            images = convert_from_bytes(pdf_bytes, dpi=150)
        except Exception as e:
            return Response({'error': f'Error converting PDF: {str(e)}'}, 
                          status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        if len(images) == 1:
            output_buffer = io.BytesIO()
            images[0].save(output_buffer, format='PNG')
            output_buffer.seek(0)
            
            response = HttpResponse(output_buffer.getvalue(), content_type='image/png')
            response['Content-Disposition'] = 'attachment; filename="page_1.png"'
            return response
        else:
            image_files = []
            for i, img in enumerate(images, 1):
                img_buffer = io.BytesIO()
                img.save(img_buffer, format='PNG')
                image_files.append((f'page_{i}.png', img_buffer.getvalue()))
            
            zip_buffer = create_zip_from_files(image_files, 'pdf_images.zip')
            
            response = HttpResponse(zip_buffer.getvalue(), content_type='application/zip')
            response['Content-Disposition'] = 'attachment; filename="pdf_images.zip"'
            return response

    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@parser_classes([MultiPartParser, FormParser])
def doc_to_pdf(request):
    try:
        uploaded_file = request.FILES.get('file')
        
        if not uploaded_file:
            return Response({'error': 'No document file provided'}, status=status.HTTP_400_BAD_REQUEST)

        filename = uploaded_file.name.lower()
        
        if not filename.endswith('.docx'):
            return Response({'error': 'Only DOCX files are supported. Legacy DOC format is not supported.'}, 
                          status=status.HTTP_400_BAD_REQUEST)

        doc = Document(uploaded_file)
        
        output_buffer = io.BytesIO()
        c = canvas.Canvas(output_buffer, pagesize=A4)
        width, height = A4
        
        y_position = height - 50
        line_height = 14
        margin = 50
        max_width = width - (2 * margin)
        
        for para in doc.paragraphs:
            text = para.text
            if not text.strip():
                y_position -= line_height
                continue
            
            words = text.split()
            current_line = ""
            
            for word in words:
                test_line = current_line + " " + word if current_line else word
                text_width = c.stringWidth(test_line, "Helvetica", 11)
                
                if text_width < max_width:
                    current_line = test_line
                else:
                    if y_position < 50:
                        c.showPage()
                        y_position = height - 50
                    
                    c.drawString(margin, y_position, current_line)
                    y_position -= line_height
                    current_line = word
            
            if current_line:
                if y_position < 50:
                    c.showPage()
                    y_position = height - 50
                c.drawString(margin, y_position, current_line)
                y_position -= line_height * 1.5
        
        c.save()
        output_buffer.seek(0)

        original_name = Path(uploaded_file.name).stem
        response = HttpResponse(output_buffer.getvalue(), content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="{original_name}.pdf"'
        
        return response

    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@parser_classes([MultiPartParser, FormParser])
def pdf_to_doc(request):
    try:
        uploaded_file = request.FILES.get('file')
        
        if not uploaded_file:
            return Response({'error': 'No PDF file provided'}, status=status.HTTP_400_BAD_REQUEST)

        pdf_reader = PdfReader(uploaded_file)
        
        doc = Document()
        
        for page_num, page in enumerate(pdf_reader.pages, 1):
            text = page.extract_text()
            if text:
                doc.add_paragraph(text)
            if page_num < len(pdf_reader.pages):
                doc.add_page_break()
        
        output_buffer = io.BytesIO()
        doc.save(output_buffer)
        output_buffer.seek(0)

        original_name = Path(uploaded_file.name).stem
        response = HttpResponse(
            output_buffer.getvalue(), 
            content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        )
        response['Content-Disposition'] = f'attachment; filename="{original_name}.docx"'
        
        return response

    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@parser_classes([MultiPartParser, FormParser])
def ppt_to_pdf(request):
    try:
        uploaded_file = request.FILES.get('file')
        
        if not uploaded_file:
            return Response({'error': 'No PowerPoint file provided'}, status=status.HTTP_400_BAD_REQUEST)

        filename = uploaded_file.name.lower()
        
        if not filename.endswith('.pptx'):
            return Response({'error': 'Only PPTX files are supported. Legacy PPT format is not supported.'}, 
                          status=status.HTTP_400_BAD_REQUEST)

        prs = Presentation(uploaded_file)
        
        output_buffer = io.BytesIO()
        c = canvas.Canvas(output_buffer, pagesize=A4)
        width, height = A4
        
        for slide_num, slide in enumerate(prs.slides, 1):
            if slide_num > 1:
                c.showPage()
            
            c.setFont("Helvetica-Bold", 14)
            c.drawString(50, height - 50, f"Slide {slide_num}")
            
            y_position = height - 80
            c.setFont("Helvetica", 11)
            
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text.strip():
                    text = shape.text
                    lines = text.split('\n')
                    
                    for line in lines:
                        if y_position < 50:
                            c.showPage()
                            y_position = height - 50
                        
                        c.drawString(50, y_position, line[:100])
                        y_position -= 16
        
        c.save()
        output_buffer.seek(0)

        original_name = Path(uploaded_file.name).stem
        response = HttpResponse(output_buffer.getvalue(), content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="{original_name}.pdf"'
        
        return response

    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@parser_classes([MultiPartParser, FormParser])
def pdf_to_ppt(request):
    try:
        uploaded_file = request.FILES.get('file')
        
        if not uploaded_file:
            return Response({'error': 'No PDF file provided'}, status=status.HTTP_400_BAD_REQUEST)

        pdf_reader = PdfReader(uploaded_file)
        
        prs = Presentation()
        prs.slide_width = Inches(10)
        prs.slide_height = Inches(7.5)
        
        blank_slide_layout = prs.slide_layouts[6]
        
        for page_num, page in enumerate(pdf_reader.pages, 1):
            slide = prs.slides.add_slide(blank_slide_layout)
            
            text = page.extract_text()
            if text:
                left = Inches(0.5)
                top = Inches(0.5)
                width = Inches(9)
                height = Inches(6.5)
                
                textbox = slide.shapes.add_textbox(left, top, width, height)
                tf = textbox.text_frame
                tf.word_wrap = True
                
                p = tf.paragraphs[0]
                p.text = text[:3000]
        
        output_buffer = io.BytesIO()
        prs.save(output_buffer)
        output_buffer.seek(0)

        original_name = Path(uploaded_file.name).stem
        response = HttpResponse(
            output_buffer.getvalue(), 
            content_type='application/vnd.openxmlformats-officedocument.presentationml.presentation'
        )
        response['Content-Disposition'] = f'attachment; filename="{original_name}.pptx"'
        
        return response

    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@parser_classes([MultiPartParser, FormParser])
def ocr_extract(request):
    try:
        uploaded_file = request.FILES.get('file')
        
        if not uploaded_file:
            return Response({'error': 'No file provided'}, status=status.HTTP_400_BAD_REQUEST)

        filename = uploaded_file.name.lower()
        extracted_text = ""

        if filename.endswith('.pdf'):
            pdf_bytes = uploaded_file.read()
            try:
                images = convert_from_bytes(pdf_bytes, dpi=200)
                for i, img in enumerate(images):
                    text = pytesseract.image_to_string(img)
                    extracted_text += f"\n--- Page {i+1} ---\n{text}"
            except Exception as e:
                return Response({'error': f'Error processing PDF for OCR: {str(e)}'}, 
                              status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        else:
            try:
                img = Image.open(uploaded_file)
                extracted_text = pytesseract.image_to_string(img)
            except Exception as e:
                return Response({'error': f'Error processing image for OCR: {str(e)}'}, 
                              status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        return Response({
            'success': True,
            'text': extracted_text.strip(),
            'extracted_text': extracted_text.strip(),
        })

    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@parser_classes([MultiPartParser, FormParser])
def password_protect(request):
    try:
        uploaded_file = request.FILES.get('file')
        password = request.data.get('password')

        if not uploaded_file:
            return Response({'error': 'No file provided'}, status=status.HTTP_400_BAD_REQUEST)
        
        if not password:
            return Response({'error': 'No password provided'}, status=status.HTTP_400_BAD_REQUEST)

        pdf_reader = PdfReader(uploaded_file)
        pdf_writer = PdfWriter()

        for page in pdf_reader.pages:
            pdf_writer.add_page(page)

        pdf_writer.encrypt(password)

        output_buffer = io.BytesIO()
        pdf_writer.write(output_buffer)
        output_buffer.seek(0)

        original_name = Path(uploaded_file.name).stem
        response = HttpResponse(output_buffer.getvalue(), content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="protected_{original_name}.pdf"'
        
        return response

    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
