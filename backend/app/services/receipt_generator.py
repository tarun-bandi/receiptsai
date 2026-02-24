import os
import tempfile

import httpx
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Spacer, Table, TableStyle, Paragraph

from app.config import get_settings


class ReceiptPDFGenerator:
    """Generates receipt PDFs and uploads them to Supabase Storage."""

    def __init__(self):
        settings = get_settings()
        self.supabase_url = settings.supabase_url
        self.supabase_key = settings.supabase_service_key
        self.bucket = settings.supabase_storage_bucket
        self.styles = getSampleStyleSheet()

    def generate_and_upload(self, receipt, line_items) -> str:
        """
        Generate a PDF receipt and upload it to Supabase Storage.

        Args:
            receipt: SQLAlchemy Receipt model with fields merchant_name,
                     amount_cents, tax_cents, tip_cents, card_brand,
                     card_last_four, transaction_at, token.
            line_items: List of SQLAlchemy ReceiptLineItem models with fields
                        name, quantity, unit_price_cents, total_cents.

        Returns:
            The storage path where the PDF was uploaded.
        """
        storage_path = f"receipts/{receipt.token}.pdf"

        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp_path = tmp.name

        try:
            self._build_pdf(tmp_path, receipt, line_items)
            self._upload_to_supabase(tmp_path, storage_path)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

        return storage_path

    def _upload_to_supabase(self, file_path: str, storage_path: str):
        """Upload a file to Supabase Storage."""
        url = f"{self.supabase_url}/storage/v1/object/{self.bucket}/{storage_path}"
        with open(file_path, "rb") as f:
            response = httpx.post(
                url,
                headers={
                    "Authorization": f"Bearer {self.supabase_key}",
                    "apikey": self.supabase_key,
                    "Content-Type": "application/pdf",
                },
                content=f.read(),
            )
            # 200 = created, 409 = already exists (upsert)
            if response.status_code == 409:
                response = httpx.put(
                    url,
                    headers={
                        "Authorization": f"Bearer {self.supabase_key}",
                        "apikey": self.supabase_key,
                        "Content-Type": "application/pdf",
                    },
                    content=open(file_path, "rb").read(),
                )
            response.raise_for_status()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _build_pdf(self, output_path: str, receipt, line_items):
        """Render receipt data into a PDF file at *output_path*."""
        doc = SimpleDocTemplate(
            output_path,
            pagesize=letter,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=72,
        )

        elements: list = []

        # --- Header (merchant name) ---
        header_style = ParagraphStyle(
            "HeaderStyle",
            parent=self.styles["Heading1"],
            alignment=1,  # center
            spaceAfter=30,
        )
        elements.append(Paragraph(receipt.merchant_name, header_style))

        # --- Transaction details ---
        transaction_date = receipt.transaction_at.strftime("%Y-%m-%d %H:%M")
        detail_lines = [
            f"Date: {transaction_date}",
            f"Card: {receipt.card_brand or ''} ending in {receipt.card_last_four or 'N/A'}",
        ]
        for line in detail_lines:
            elements.append(Paragraph(line, self.styles["Normal"]))
            elements.append(Spacer(1, 12))

        # --- Line-items table ---
        table_data = [["Item", "Qty", "Unit Price", "Total"]]

        for item in line_items:
            table_data.append([
                item.name,
                str(item.quantity),
                f"${item.unit_price_cents / 100:.2f}",
                f"${item.total_cents / 100:.2f}",
            ])

        # Summary rows
        subtotal = receipt.amount_cents / 100
        tax = receipt.tax_cents / 100 if receipt.tax_cents else 0
        tip = receipt.tip_cents / 100 if receipt.tip_cents else 0
        total = subtotal + tax + tip

        table_data.append(["", "", "Subtotal:", f"${subtotal:.2f}"])
        if tax:
            table_data.append(["", "", "Tax:", f"${tax:.2f}"])
        if tip:
            table_data.append(["", "", "Tip:", f"${tip:.2f}"])
        table_data.append(["", "", "Total:", f"${total:.2f}"])

        table = Table(table_data, colWidths=[240, 75, 75, 75])
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 14),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
            ("BACKGROUND", (0, -1), (-1, -1), colors.beige),
            ("TEXTCOLOR", (0, 1), (-1, -1), colors.black),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 1), (-1, -1), 12),
            ("ALIGN", (-1, 0), (-1, -1), "RIGHT"),
            ("GRID", (0, 0), (-1, -1), 1, colors.black),
        ]))

        elements.append(Spacer(1, 30))
        elements.append(table)

        doc.build(elements)
