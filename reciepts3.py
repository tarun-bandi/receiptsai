##AWS ARN: arn:aws:s3:::nfcreceiptsai

import boto3
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from datetime import datetime
import os

class ReceiptGenerator:
    def __init__(self, aws_access_key_id, aws_secret_access_key, bucket_name):
        self.s3_client = boto3.client(
            's3',
            aws_access_key_id=aws_access_key_id,
            aws_secret_access_key=aws_secret_access_key
        )
        self.bucket_name = bucket_name
        self.styles = getSampleStyleSheet()
        
    def generate_receipt(self, receipt_data, output_filename):
        """
        Generate a PDF receipt from the provided data
        
        receipt_data should be a dictionary containing:
        - company_name: str
        - receipt_number: str
        - date: str
        - items: list of dicts with 'description', 'quantity', 'unit_price'
        - customer_info: dict with 'name', 'address', 'email'
        """
        doc = SimpleDocTemplate(
            output_filename,
            pagesize=letter,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=72
        )
        
        # List to hold the flowables (content elements)
        elements = []
        
        # Add company header
        header_style = ParagraphStyle(
            'HeaderStyle',
            parent=self.styles['Heading1'],
            alignment=1,  # Center alignment
            spaceAfter=30
        )
        elements.append(Paragraph(receipt_data['company_name'], header_style))
        
        # Add receipt details
        receipt_info = [
            f"Receipt Number: {receipt_data['receipt_number']}",
            f"Date: {receipt_data['date']}",
            f"\nBill To:",
            f"{receipt_data['customer_info']['name']}",
            f"{receipt_data['customer_info']['address']}",
            f"{receipt_data['customer_info']['email']}"
        ]
        
        for line in receipt_info:
            elements.append(Paragraph(line, self.styles['Normal']))
            elements.append(Spacer(1, 12))
        
        # Create items table
        items_data = [['Description', 'Quantity', 'Unit Price', 'Total']]
        total_amount = 0
        
        for item in receipt_data['items']:
            total = item['quantity'] * item['unit_price']
            total_amount += total
            items_data.append([
                item['description'],
                str(item['quantity']),
                f"${item['unit_price']:.2f}",
                f"${total:.2f}"
            ])
        
        # Add total row
        items_data.append(['', '', 'Total:', f"${total_amount:.2f}"])
        
        # Create and style the table
        table = Table(items_data, colWidths=[240, 75, 75, 75])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 14),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, -1), (-1, -1), colors.beige),
            ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 12),
            ('ALIGN', (-1, 0), (-1, -1), 'RIGHT'),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        
        elements.append(Spacer(1, 30))
        elements.append(table)
        
        # Build the PDF
        doc.build(elements)
        
    def upload_to_s3(self, file_path, s3_key=None):
        """
        Upload the generated PDF to S3
        """
        if s3_key is None:
            s3_key = os.path.basename(file_path)
            
        try:
            self.s3_client.upload_file(file_path, self.bucket_name, s3_key)
            return f"s3://{self.bucket_name}/{s3_key}"
        except Exception as e:
            raise Exception(f"Failed to upload to S3: {str(e)}")

# Example usage
if __name__ == "__main__":
    # AWS credentials and bucket configuration
    AWS_ACCESS_KEY_ID = os.environ['AWS_ACCESS_KEY_ID']
    AWS_SECRET_ACCESS_KEY = os.environ['AWS_SECRET_ACCESS_KEY']
    BUCKET_NAME = 'nfcreceiptsai'

    # Initialize the receipt generator
    generator = ReceiptGenerator(AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, BUCKET_NAME)
    
    # Sample receipt data
    receipt_data = {
        'company_name': 'My Company Inc.',
        'receipt_number': 'RCP-2025-002',
        'date': datetime.now().strftime('%Y-%m-%d'),
        'customer_info': {
            'name': 'John Doe',
            'address': '123 Main St, City, Country',
            'email': 'john.doe@email.com'
        },
        'items': [
            {
                'description': 'Product A',
                'quantity': 2,
                'unit_price': 99.99
            },
            {
                'description': 'Product B',
                'quantity': 1,
                'unit_price': 49.99
            }
        ]
    }
    
    # Generate and upload receipt
    output_filename = f"receipt_{receipt_data['receipt_number']}.pdf"
    generator.generate_receipt(receipt_data, output_filename)
    s3_url = generator.upload_to_s3(output_filename)
    print(f"Receipt uploaded successfully to: {s3_url}")
    
    # Optionally, clean up local PDF file
    os.remove(output_filename)