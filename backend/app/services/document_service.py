"""
Сервис для обработки документов (PDF, TXT)
Chunking, извлечение текста, подготовка для RAG
"""

import io
import re
from dataclasses import dataclass
from typing import List, Optional

import fitz  # PyMuPDF
import structlog

from app.core.config import settings

logger = structlog.get_logger()


@dataclass
class DocumentChunk:
    """Чанк документа"""
    content: str
    chunk_index: int
    token_count: int
    page_number: Optional[int] = None
    metadata: Optional[dict] = None


@dataclass
class ExtractedDocument:
    """Извлечённый документ"""
    filename: str
    mime_type: str
    text: str
    total_pages: Optional[int] = None
    metadata: Optional[dict] = None


class DocumentProcessor:
    """Процессор для извлечения текста из различных форматов"""

    # Примерные токены на символ (для оценки)
    CHARS_PER_TOKEN = 4

    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 200):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def extract_pdf(self, file_content: bytes, filename: str) -> ExtractedDocument:
        """Извлечение текста из PDF с помощью PyMuPDF"""
        try:
            doc = fitz.open(stream=file_content, filetype="pdf")
            text_parts = []

            for page_num, page in enumerate(doc):
                page_text = page.get_text()
                if page_text.strip():
                    text_parts.append(f"--- Page {page_num + 1} ---\n{page_text}")

            full_text = "\n\n".join(text_parts)
            total_pages = len(doc)
            doc.close()

            logger.info(
                "document.pdf_extracted",
                filename=filename,
                pages=total_pages,
                text_length=len(full_text)
            )

            return ExtractedDocument(
                filename=filename,
                mime_type="application/pdf",
                text=full_text,
                total_pages=total_pages,
                metadata={"extraction_method": "pymupdf"}
            )

        except Exception as e:
            logger.error(
                "document.pdf_extraction_failed",
                filename=filename,
                error=str(e)
            )
            raise

    def extract_txt(self, file_content: bytes, filename: str) -> ExtractedDocument:
        """Извлечение текста из TXT файла"""
        try:
            # Пробуем разные кодировки
            for encoding in ["utf-8", "utf-16", "windows-1251", "iso-8859-1"]:
                try:
                    text = file_content.decode(encoding)
                    break
                except UnicodeDecodeError:
                    continue
            else:
                raise ValueError("Could not decode file with any encoding")

            logger.info(
                "document.txt_extracted",
                filename=filename,
                text_length=len(text)
            )

            return ExtractedDocument(
                filename=filename,
                mime_type="text/plain",
                text=text,
                metadata={"extraction_method": "direct", "encoding": encoding}
            )

        except Exception as e:
            logger.error(
                "document.txt_extraction_failed",
                filename=filename,
                error=str(e)
            )
            raise

    def extract(self, file_content: bytes, filename: str, mime_type: str) -> ExtractedDocument:
        """Универсальный метод извлечения"""
        mime_type = mime_type.lower()

        if mime_type == "application/pdf" or filename.endswith(".pdf"):
            return self.extract_pdf(file_content, filename)
        elif mime_type in ["text/plain", "text/markdown"] or filename.endswith((".txt", ".md")):
            return self.extract_txt(file_content, filename)
        else:
            raise ValueError(f"Unsupported file type: {mime_type}")

    def create_chunks(self, document: ExtractedDocument) -> List[DocumentChunk]:
        """Разбиение документа на чанки с перекрытием"""
        text = document.text
        chunks = []

        # Нормализация текста
        text = self._normalize_text(text)

        # Разбиение на параграфы/секции
        paragraphs = self._split_into_paragraphs(text)

        current_chunk = []
        current_length = 0
        chunk_index = 0

        for para in paragraphs:
            para_length = len(para)

            if current_length + para_length > self.chunk_size and current_chunk:
                # Сохраняем текущий чанк
                chunk_text = "\n\n".join(current_chunk)
                chunks.append(self._create_chunk(chunk_text, chunk_index))
                chunk_index += 1

                # Оставляем overlap для следующего чанка
                overlap_text = current_chunk[-1] if len(current_chunk) > 1 else ""
                current_chunk = [overlap_text, para] if overlap_text else [para]
                current_length = len(overlap_text) + para_length if overlap_text else para_length
            else:
                current_chunk.append(para)
                current_length += para_length

        # Добавляем последний чанк
        if current_chunk:
            chunk_text = "\n\n".join(current_chunk)
            chunks.append(self._create_chunk(chunk_text, chunk_index))

        logger.info(
            "document.chunked",
            filename=document.filename,
            total_chunks=len(chunks),
            chunk_size=self.chunk_size,
            overlap=self.chunk_overlap
        )

        return chunks

    def _normalize_text(self, text: str) -> str:
        """Нормализация текста"""
        # Убираем лишние пробелы
        text = re.sub(r"\s+", " ", text)
        # Убираем множественные переносы строк
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def _split_into_paragraphs(self, text: str) -> List[str]:
        """Разбиение текста на параграфы"""
        # Сначала пробуем по заголовкам страниц (для PDF)
        if "--- Page" in text:
            sections = re.split(r"(--- Page \d+ ---)", text)
            paragraphs = []
            for i in range(0, len(sections) - 1, 2):
                if i + 1 < len(sections):
                    paragraphs.append(sections[i] + sections[i + 1])
            if paragraphs:
                return paragraphs

        # Разбиение по пустым строкам
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]

        # Если параграф слишком большой, разбиваем на предложения
        result = []
        for para in paragraphs:
            if len(para) > self.chunk_size:
                sentences = re.split(r"(?<=[.!?])\s+", para)
                current_part = ""
                for sent in sentences:
                    if len(current_part) + len(sent) < self.chunk_size:
                        current_part += " " + sent if current_part else sent
                    else:
                        if current_part:
                            result.append(current_part)
                        current_part = sent
                if current_part:
                    result.append(current_part)
            else:
                result.append(para)

        return result

    def _create_chunk(self, text: str, chunk_index: int) -> DocumentChunk:
        """Создание объекта чанка"""
        token_count = len(text) // self.CHARS_PER_TOKEN

        # Пытаемся найти номер страницы
        page_match = re.search(r"--- Page (\d+) ---", text)
        page_number = int(page_match.group(1)) if page_match else None

        # Очищаем текст от меток страниц
        clean_text = re.sub(r"--- Page \d+ ---\n?", "", text).strip()

        return DocumentChunk(
            content=clean_text,
            chunk_index=chunk_index,
            token_count=token_count,
            page_number=page_number
        )


# Глобальный экземпляр
document_processor = DocumentProcessor()
