from fastapi import APIRouter, Depends, Query
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.database import get_db
from app.models.models import Receipt, ReceiptLineItem

router = APIRouter(tags=["merchant-page"])


MERCHANT_PAGE_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>ReceiptsAI - Merchant Setup</title>
  <style>
    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
      background: #f5f5f7;
      color: #1a1a2e;
      min-height: 100vh;
      display: flex;
      justify-content: center;
      align-items: center;
    }}
    .container {{
      max-width: 480px;
      padding: 48px 32px;
      text-align: center;
    }}
    .logo {{
      font-size: 32px;
      font-weight: 800;
      letter-spacing: -1px;
      margin-bottom: 8px;
    }}
    .subtitle {{
      color: #666;
      font-size: 16px;
      margin-bottom: 40px;
    }}
    .features {{
      text-align: left;
      margin-bottom: 40px;
    }}
    .feature {{
      display: flex;
      align-items: flex-start;
      gap: 12px;
      margin-bottom: 20px;
    }}
    .feature-icon {{
      width: 40px;
      height: 40px;
      background: #1a1a2e;
      color: #fff;
      border-radius: 10px;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 18px;
      flex-shrink: 0;
    }}
    .feature h3 {{ font-size: 15px; margin-bottom: 2px; }}
    .feature p {{ font-size: 13px; color: #666; }}
    .connect-btn {{
      display: inline-block;
      background: #1a1a2e;
      color: #fff;
      text-decoration: none;
      padding: 16px 40px;
      border-radius: 12px;
      font-size: 17px;
      font-weight: 600;
      transition: opacity 0.2s;
    }}
    .connect-btn:hover {{ opacity: 0.85; }}
    .note {{
      font-size: 12px;
      color: #999;
      margin-top: 16px;
    }}
  </style>
</head>
<body>
  <div class="container">
    <div class="logo">ReceiptsAI</div>
    <p class="subtitle">Digital receipts for your customers</p>

    <div class="features">
      <div class="feature">
        <div class="feature-icon">1</div>
        <div>
          <h3>Connect your {provider_display} account</h3>
          <p>Authorize ReceiptsAI to read payment data from your terminals.</p>
        </div>
      </div>
      <div class="feature">
        <div class="feature-icon">2</div>
        <div>
          <h3>QR codes appear automatically</h3>
          <p>After each payment, a QR code shows on your terminal screen.</p>
        </div>
      </div>
      <div class="feature">
        <div class="feature-icon">3</div>
        <div>
          <h3>Customers scan and save</h3>
          <p>They get a digital receipt instantly — no paper, no email required.</p>
        </div>
      </div>
    </div>

    <a href="{authorize_url}" class="connect-btn">Connect with {provider_display}</a>
    <p class="note">You'll be redirected to {provider_display} to approve permissions.</p>
  </div>
</body>
</html>"""


@router.get("/merchants", response_class=HTMLResponse)
async def merchant_page(provider: str = Query(default="square")):
    settings = get_settings()
    authorize_url = f"{settings.app_base_url}/api/merchants/{provider}/authorize"
    provider_display = provider.title()
    html = MERCHANT_PAGE_HTML.replace("{authorize_url}", authorize_url).replace(
        "{provider_display}", provider_display
    )
    return html


# Receipt deep link landing page (for users without the app)
def _render_receipt_html(receipt: Receipt, line_items: list[ReceiptLineItem]) -> str:
    amount = f"${receipt.amount_cents / 100:.2f}" if receipt.amount_cents else "$0.00"
    tax = f"${receipt.tax_cents / 100:.2f}" if receipt.tax_cents else "$0.00"
    tip = f"${receipt.tip_cents / 100:.2f}" if receipt.tip_cents else "$0.00"
    total_cents = (receipt.amount_cents or 0) + (receipt.tax_cents or 0) + (receipt.tip_cents or 0)
    total = f"${total_cents / 100:.2f}"
    date_str = receipt.transaction_at.strftime("%b %d, %Y at %I:%M %p") if receipt.transaction_at else ""
    card_info = ""
    if receipt.card_brand and receipt.card_last_four:
        card_info = f"{receipt.card_brand} ending in {receipt.card_last_four}"

    items_html = ""
    if line_items:
        rows = ""
        for item in line_items:
            item_total = f"${item.total_cents / 100:.2f}" if item.total_cents else ""
            qty = f" x{item.quantity}" if item.quantity and item.quantity > 1 else ""
            rows += f'<tr><td>{item.name or "Item"}{qty}</td><td class="amount">{item_total}</td></tr>'
        items_html = f'<table class="items"><tbody>{rows}</tbody></table><hr>'

    settings = get_settings()
    pdf_url = ""
    if receipt.pdf_s3_key:
        pdf_url = f'{settings.supabase_url}/storage/v1/object/public/{settings.supabase_storage_bucket}/{receipt.pdf_s3_key}'

    pdf_btn = f'<a href="{pdf_url}" class="pdf-btn" target="_blank">Download PDF</a>' if pdf_url else ""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Receipt - {receipt.merchant_name or "ReceiptsAI"}</title>
  <style>
    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
      background: #f5f5f7;
      color: #1a1a2e;
      min-height: 100vh;
      display: flex;
      justify-content: center;
      padding: 24px 16px;
    }}
    .receipt {{
      background: #fff;
      max-width: 420px;
      width: 100%;
      border-radius: 16px;
      box-shadow: 0 2px 12px rgba(0,0,0,0.08);
      padding: 32px 28px;
      align-self: flex-start;
    }}
    .merchant {{ font-size: 22px; font-weight: 700; text-align: center; margin-bottom: 4px; }}
    .date {{ font-size: 14px; color: #888; text-align: center; margin-bottom: 24px; }}
    hr {{ border: none; border-top: 1px solid #eee; margin: 16px 0; }}
    .items {{ width: 100%; border-collapse: collapse; }}
    .items td {{ padding: 8px 0; font-size: 15px; }}
    .items td.amount {{ text-align: right; font-variant-numeric: tabular-nums; }}
    .row {{ display: flex; justify-content: space-between; padding: 6px 0; font-size: 15px; }}
    .row.total {{ font-weight: 700; font-size: 18px; padding: 12px 0; }}
    .card {{ font-size: 13px; color: #888; text-align: center; margin-top: 16px; }}
    .pdf-btn {{
      display: block;
      text-align: center;
      background: #1a1a2e;
      color: #fff;
      text-decoration: none;
      padding: 14px;
      border-radius: 12px;
      font-size: 15px;
      font-weight: 600;
      margin-top: 20px;
    }}
    .branding {{ text-align: center; margin-top: 20px; font-size: 12px; color: #bbb; }}
  </style>
</head>
<body>
  <div class="receipt">
    <div class="merchant">{receipt.merchant_name or "Receipt"}</div>
    <div class="date">{date_str}</div>
    <hr>
    {items_html}
    <div class="row"><span>Subtotal</span><span>{amount}</span></div>
    <div class="row"><span>Tax</span><span>{tax}</span></div>
    {"<div class='row'><span>Tip</span><span>" + tip + "</span></div>" if receipt.tip_cents else ""}
    <hr>
    <div class="row total"><span>Total</span><span>{total}</span></div>
    {"<div class='card'>" + card_info + "</div>" if card_info else ""}
    {pdf_btn}
    <div class="branding">Powered by ReceiptsAI</div>
  </div>
</body>
</html>"""


RECEIPT_NOT_FOUND_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Receipt Not Found - ReceiptsAI</title>
  <style>
    * { margin: 0; padding: 0; box-sizing: border-box; }
    body { font-family: -apple-system, BlinkMacSystemFont, sans-serif; background: #f5f5f7; min-height: 100vh; display: flex; justify-content: center; align-items: center; }
    .container { max-width: 400px; padding: 48px 32px; text-align: center; }
    .title { font-size: 24px; font-weight: 700; margin-bottom: 12px; }
    .message { font-size: 16px; color: #666; line-height: 1.5; }
  </style>
</head>
<body>
  <div class="container">
    <div class="title">Receipt Not Found</div>
    <p class="message">This receipt link may have expired or is invalid.</p>
  </div>
</body>
</html>"""


@router.get("/r/{token}", response_class=HTMLResponse)
async def receipt_deep_link(token: str, db: AsyncSession = Depends(get_db)):
    """Show receipt details on web. Universal Links will intercept this
    and open the app directly if it is installed."""
    result = await db.execute(select(Receipt).where(Receipt.token == token))
    receipt = result.scalar_one_or_none()
    if not receipt:
        return HTMLResponse(RECEIPT_NOT_FOUND_HTML, status_code=404)

    items_result = await db.execute(
        select(ReceiptLineItem).where(ReceiptLineItem.receipt_id == receipt.id)
    )
    line_items = items_result.scalars().all()

    return HTMLResponse(_render_receipt_html(receipt, line_items))
