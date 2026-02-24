from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from app.config import get_settings

router = APIRouter(tags=["merchant-page"])


MERCHANT_PAGE_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>ReceiptsAI - Merchant Setup</title>
  <style>
    * { margin: 0; padding: 0; box-sizing: border-box; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
      background: #f5f5f7;
      color: #1a1a2e;
      min-height: 100vh;
      display: flex;
      justify-content: center;
      align-items: center;
    }
    .container {
      max-width: 480px;
      padding: 48px 32px;
      text-align: center;
    }
    .logo {
      font-size: 32px;
      font-weight: 800;
      letter-spacing: -1px;
      margin-bottom: 8px;
    }
    .subtitle {
      color: #666;
      font-size: 16px;
      margin-bottom: 40px;
    }
    .features {
      text-align: left;
      margin-bottom: 40px;
    }
    .feature {
      display: flex;
      align-items: flex-start;
      gap: 12px;
      margin-bottom: 20px;
    }
    .feature-icon {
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
    }
    .feature h3 { font-size: 15px; margin-bottom: 2px; }
    .feature p { font-size: 13px; color: #666; }
    .connect-btn {
      display: inline-block;
      background: #1a1a2e;
      color: #fff;
      text-decoration: none;
      padding: 16px 40px;
      border-radius: 12px;
      font-size: 17px;
      font-weight: 600;
      transition: opacity 0.2s;
    }
    .connect-btn:hover { opacity: 0.85; }
    .note {
      font-size: 12px;
      color: #999;
      margin-top: 16px;
    }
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
          <h3>Connect your Square account</h3>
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

    <a href="{authorize_url}" class="connect-btn">Connect with Square</a>
    <p class="note">You'll be redirected to Square to approve permissions.</p>
  </div>
</body>
</html>"""


@router.get("/merchants", response_class=HTMLResponse)
async def merchant_page():
    settings = get_settings()
    authorize_url = f"{settings.app_base_url}/api/merchants/authorize"
    return MERCHANT_PAGE_HTML.replace("{authorize_url}", authorize_url)


# Receipt deep link landing page (for users without the app)
RECEIPT_PAGE_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Your Receipt - ReceiptsAI</title>
  <style>
    * { margin: 0; padding: 0; box-sizing: border-box; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
      background: #f5f5f7;
      color: #1a1a2e;
      min-height: 100vh;
      display: flex;
      justify-content: center;
      align-items: center;
    }
    .container {
      max-width: 400px;
      padding: 48px 32px;
      text-align: center;
    }
    .logo { font-size: 28px; font-weight: 800; margin-bottom: 24px; }
    .message { font-size: 16px; color: #666; margin-bottom: 32px; line-height: 1.5; }
    .app-btn {
      display: inline-block;
      background: #1a1a2e;
      color: #fff;
      text-decoration: none;
      padding: 14px 36px;
      border-radius: 12px;
      font-size: 16px;
      font-weight: 600;
    }
  </style>
</head>
<body>
  <div class="container">
    <div class="logo">ReceiptsAI</div>
    <p class="message">Download the ReceiptsAI app to view and save your digital receipt.</p>
    <a href="#" class="app-btn">Download on the App Store</a>
  </div>
</body>
</html>"""


@router.get("/r/{token}", response_class=HTMLResponse)
async def receipt_deep_link(token: str):
    """Fallback page when the app isn't installed. Universal Links will intercept this
    and open the app directly if it is installed."""
    return RECEIPT_PAGE_HTML
